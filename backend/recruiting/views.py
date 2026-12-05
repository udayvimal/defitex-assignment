from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from actions.models import AuditLog
from core import permissions
from core.errors import Conflict, DomainError, PermissionDenied
from recruiting import importer, services
from recruiting.models import Candidate, ImportReport, Job, Stage
from recruiting.serializers import (
    CandidateSerializer, ImportReportSerializer, JobSerializer, StageEventSerializer,
)


def _require(decision):
    if not decision:
        raise PermissionDenied(decision.reason)


def _version_from(request) -> int:
    raw = request.data.get("version", request.query_params.get("version"))
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise DomainError("Send the 'version' you are editing, so concurrent edits are not lost.")


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer

    def get_queryset(self):
        qs = Job.objects.select_related("recruiter", "hiring_manager")
        if status_ := self.request.query_params.get("status"):
            qs = qs.filter(status=status_)
        return qs

    def list(self, request, *args, **kwargs):
        jobs = list(self.get_queryset())
        counts = {}
        for row in Candidate.objects.values("job_id", "stage").annotate(n=Count("id")):
            counts.setdefault(row["job_id"], {})[row["stage"]] = row["n"]
        for job in jobs:
            job._stage_counts = counts.get(job.id, {})
        return Response(self.get_serializer(jobs, many=True).data)

    def perform_create(self, serializer):
        _require(permissions.can_write_anything(self.request.user))
        user = self.request.user
        extra = {}
        if not serializer.validated_data.get("recruiter") and user.role == user.Role.RECRUITER:
            extra["recruiter"] = user
        if not serializer.validated_data.get("hiring_manager") and user.role == user.Role.HIRING_MANAGER:
            extra["hiring_manager"] = user
        job = serializer.save(**extra)
        services.audit_job(user, AuditLog.Action.CREATE, job, None)

    def perform_update(self, serializer):
        _require(permissions.can_manage_job(self.request.user, serializer.instance))
        before = services.job_snapshot(serializer.instance)
        job = serializer.save()
        services.audit_job(self.request.user, AuditLog.Action.UPDATE, job, before)

    def perform_destroy(self, instance):
        _require(permissions.can_manage_job(self.request.user, instance))
        if instance.candidates.exists():
            raise Conflict("This job still has candidates. Close it instead of deleting it.")
        services.audit_job(self.request.user, AuditLog.Action.DELETE, instance, services.job_snapshot(instance))
        instance.delete()


class CandidateViewSet(viewsets.ModelViewSet):
    """Candidates. All writes go through recruiting.services (permissions, versions, audit)."""

    serializer_class = CandidateSerializer

    ORDERINGS = {
        "name": "full_name", "-name": "-full_name", "updated": "updated_at", "-updated": "-updated_at",
        "notice": "notice_period_days", "-notice": "-notice_period_days",
        "ctc": "expected_ctc_lpa", "-ctc": "-expected_ctc_lpa",
        "experience": "experience_years", "-experience": "-experience_years",
    }

    def get_queryset(self):
        qs = Candidate.objects.select_related("job")
        p = self.request.query_params
        if q := p.get("q", "").strip():
            qs = qs.filter(
                Q(full_name__icontains=q) | Q(email__icontains=q) | Q(skills__icontains=q)
                | Q(current_company__icontains=q) | Q(location__icontains=q)
            )
        if job := p.get("job"):
            qs = qs.filter(job_id=job)
        if stage := p.get("stage"):
            qs = qs.filter(stage__in=stage.split(","))
        if within := p.get("join_within_days"):
            qs = filter_join_within(qs, int(within))
        return qs.order_by(self.ORDERINGS.get(p.get("ordering", ""), "full_name"), "id")

    def create(self, request, *args, **kwargs):
        candidate = services.create_candidate(data=request.data, actor=request.user)
        return Response(self.get_serializer(candidate).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        changes = {k: v for k, v in request.data.items() if k != "version"}
        candidate, _ = services.update_candidate(
            candidate_id=int(kwargs["pk"]), changes=changes, actor=request.user,
            expected_version=_version_from(request),
        )
        return Response(self.get_serializer(candidate).data)

    def destroy(self, request, *args, **kwargs):
        services.delete_candidate(
            candidate_id=int(kwargs["pk"]), actor=request.user, expected_version=_version_from(request)
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def move(self, request, pk=None):
        """Move to another hiring stage: {"to_stage": "interview", "version": 3}."""
        to_stage = request.data.get("to_stage")
        if to_stage not in Stage.values:
            raise DomainError(f"Unknown stage '{to_stage}'. Use one of: {', '.join(Stage.values)}.")
        candidate, _ = services.update_candidate(
            candidate_id=int(pk), changes={"stage": to_stage}, actor=request.user,
            expected_version=_version_from(request),
        )
        return Response(self.get_serializer(candidate).data)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        candidate = self.get_object()
        return Response(StageEventSerializer(candidate.stage_events.select_related("actor"), many=True).data)


def filter_join_within(qs, days: int):
    """Candidates who can start within `days` days: a known date wins, otherwise notice period."""
    cutoff = timezone.localdate() + timedelta(days=days)
    return qs.filter(
        Q(available_from__isnull=False, available_from__lte=cutoff)
        | Q(available_from__isnull=True, notice_period_days__isnull=False, notice_period_days__lte=days)
    )


class ImportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """POST a CSV to preview the clean-up; POST /{id}/commit/ to actually import it."""

    serializer_class = ImportReportSerializer
    parser_classes = [MultiPartParser, JSONParser]
    queryset = ImportReport.objects.all()

    def create(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise DomainError("Attach a CSV file in the 'file' field.")
        if upload.size > 2 * 1024 * 1024:
            raise DomainError("CSV is larger than 2 MB.")
        report = importer.preview(content=upload.read(), filename=upload.name, actor=request.user)
        return Response(self.get_serializer(report).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def commit(self, request, pk=None):
        report = importer.commit(report_id=int(pk), actor=request.user)
        return Response(self.get_serializer(report).data)
