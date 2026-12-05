from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from actions import services
from actions.models import AuditLog, PendingAction


class PendingActionSerializer(serializers.ModelSerializer):
    candidate_name = serializers.CharField(source="candidate.full_name", read_only=True)
    candidate_job = serializers.CharField(source="candidate.job.title", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    summary = serializers.SerializerMethodField()

    class Meta:
        model = PendingAction
        fields = [
            "id",
            "kind",
            "status",
            "status_label",
            "candidate",
            "candidate_name",
            "candidate_job",
            "base_version",
            "before",
            "changes",
            "reason",
            "summary",
            "expires_at",
            "decided_at",
            "error",
            "created_at",
        ]

    def get_summary(self, obj):
        return services.describe(obj)


def serialize_proposal(action: PendingAction) -> dict:
    """Proposal as sent to the proposer's browser: includes the approval token."""
    return {**PendingActionSerializer(action).data, "approval_token": action.approval_token}


class PendingActionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Your own proposals. Approve/reject need the token that came with the proposal."""

    serializer_class = PendingActionSerializer

    def get_queryset(self):
        qs = PendingAction.objects.filter(proposed_by=self.request.user).select_related("candidate__job")
        if status := self.request.query_params.get("status"):
            qs = qs.filter(status=status)
        return qs

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        pending, already = services.approve(action_id=int(pk), token=request.data.get("token"), user=request.user)
        return Response({**PendingActionSerializer(pending).data, "already_executed": already})

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        pending = services.reject(action_id=int(pk), token=request.data.get("token"), user=request.user)
        return Response(PendingActionSerializer(pending).data)


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.display_name", read_only=True, default=None)
    action_label = serializers.CharField(source="get_action_display", read_only=True)
    via_label = serializers.CharField(source="get_via_display", read_only=True)
    undone = serializers.SerializerMethodField()
    can_undo = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "action",
            "action_label",
            "via",
            "via_label",
            "actor_name",
            "entity_type",
            "entity_id",
            "entity_label",
            "before",
            "after",
            "pending_action",
            "undo_of",
            "undone",
            "can_undo",
            "created_at",
        ]

    def get_undone(self, obj):
        return hasattr(obj, "undone_by") and obj.undone_by is not None

    def get_can_undo(self, obj):
        return obj.entity_type == "candidate" and obj.action == AuditLog.Action.UPDATE and not self.get_undone(obj)


class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor", "undone_by")
        p = self.request.query_params
        if entity_type := p.get("entity_type"):
            qs = qs.filter(entity_type=entity_type)
        if entity_id := p.get("entity_id"):
            qs = qs.filter(entity_id=entity_id)
        if via := p.get("via"):
            qs = qs.filter(via=via)
        if act := p.get("action"):
            qs = qs.filter(action__in=act.split(","))
        return qs

    @action(detail=True, methods=["post"])
    def undo(self, request, pk=None):
        entry = services.undo(entry_id=int(pk), user=request.user)
        return Response(AuditLogSerializer(entry).data)
