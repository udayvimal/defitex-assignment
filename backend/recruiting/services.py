"""The single write path for candidates and jobs.

The REST API, the agent's approved actions, undo and the CSV import all call
these functions. That is what makes the safety rules hold everywhere: version
checks, permission checks, stage-transition rules and the audit log are applied
here, once, and nowhere else.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from actions.models import AuditLog
from core import permissions
from core.errors import DomainError, InvalidTransition, PermissionDenied, StaleVersion
from recruiting.models import TRANSITIONS, Candidate, Job, Stage, StageEvent
from recruiting.serializers import CandidateSerializer

SNAPSHOT_FIELDS = [
    "full_name", "email", "phone", "location", "current_company", "skills",
    "experience_years", "job_id", "stage", "notice_period_days", "available_from",
    "expected_ctc_lpa", "source", "notes", "version",
]


def _jsonable(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def snapshot(candidate: Candidate) -> dict:
    return {f: _jsonable(getattr(candidate, f)) for f in SNAPSHOT_FIELDS}


def validate_changes(candidate: Candidate | None, changes: dict) -> dict:
    """Run raw input through the same serializer the API uses. Returns python values."""
    serializer = CandidateSerializer(instance=candidate, data=changes, partial=candidate is not None)
    if not serializer.is_valid():
        errors = {k: [str(e) for e in v] for k, v in serializer.errors.items()}
        first = next(iter(errors.items()))
        raise DomainError(f"{first[0]}: {first[1][0]}", fields=errors)
    return dict(serializer.validated_data)


def _require(decision: permissions.Decision):
    if not decision:
        raise PermissionDenied(decision.reason)


def check_transition(from_stage: str, to_stage: str):
    if to_stage not in TRANSITIONS.get(from_stage, set()):
        allowed = ", ".join(Stage(s).label for s in sorted(TRANSITIONS.get(from_stage, set()))) or "nothing"
        raise InvalidTransition(
            f"Cannot move from {Stage(from_stage).label} to {Stage(to_stage).label}. Allowed next: {allowed}."
        )


@transaction.atomic
def create_candidate(*, data: dict, actor, via: str = AuditLog.Via.UI) -> Candidate:
    validated = validate_changes(None, data)
    _require(permissions.can_manage_job(actor, validated["job"]))
    if validated.get("stage") == Stage.HIRED and actor.role != actor.Role.HIRING_MANAGER:
        raise PermissionDenied("Only a hiring manager can mark a candidate as Hired.")
    candidate = Candidate.objects.create(**validated)
    StageEvent.objects.create(candidate=candidate, from_stage="", to_stage=candidate.stage, actor=actor, via=via)
    AuditLog.objects.create(
        actor=actor, action=AuditLog.Action.CREATE, via=via, entity_type="candidate",
        entity_id=candidate.pk, entity_label=candidate.full_name, before=None, after=snapshot(candidate),
    )
    return candidate


@transaction.atomic
def update_candidate(
    *,
    candidate_id: int,
    changes: dict,
    actor,
    expected_version: int | None,
    via: str = AuditLog.Via.UI,
    enforce_transitions: bool = True,
    action: str = AuditLog.Action.UPDATE,
    undo_of: AuditLog | None = None,
    pending_action=None,
) -> tuple[Candidate, AuditLog | None]:
    """Apply a partial update. Returns (candidate, audit entry or None if nothing changed).

    Raises StaleVersion (409) if the record changed since the caller read it.
    """
    try:
        candidate = Candidate.objects.select_for_update().select_related("job").get(pk=candidate_id)
    except Candidate.DoesNotExist:
        raise DomainError(f"Candidate #{candidate_id} does not exist.")

    if expected_version is not None and candidate.version != expected_version:
        raise StaleVersion(
            f"{candidate.full_name} was changed by someone else (now version {candidate.version}, "
            f"you had version {expected_version}). Reload and try again.",
            current_version=candidate.version,
        )

    validated = validate_changes(candidate, changes)
    other_fields = [f for f in validated if f != "stage"]

    if "job" in validated:
        _require(permissions.can_manage_job(actor, validated["job"]))
        other_fields.remove("job")
    _require(permissions.can_edit_candidate(actor, candidate, fields=other_fields))

    new_stage = validated.get("stage")
    if new_stage and new_stage != candidate.stage:
        _require(permissions.can_move_stage(actor, candidate, new_stage))
        if enforce_transitions:
            check_transition(candidate.stage, new_stage)

    before = snapshot(candidate)
    old_stage = candidate.stage
    for field, value in validated.items():
        setattr(candidate, field, value)
    after_preview = snapshot(candidate)
    changed = [f for f in SNAPSHOT_FIELDS if f != "version" and before[f] != after_preview[f]]
    if not changed:
        return candidate, None

    candidate.version += 1
    candidate.save()
    if candidate.stage != old_stage:
        StageEvent.objects.create(
            candidate=candidate, from_stage=old_stage, to_stage=candidate.stage, actor=actor, via=via
        )
    after = snapshot(candidate)
    audit = AuditLog.objects.create(
        actor=actor, action=action, via=via, entity_type="candidate", entity_id=candidate.pk,
        entity_label=candidate.full_name,
        before={f: before[f] for f in changed + ["version"]},
        after={f: after[f] for f in changed + ["version"]},
        undo_of=undo_of, pending_action=pending_action,
    )
    return candidate, audit


@transaction.atomic
def delete_candidate(*, candidate_id: int, actor, expected_version: int | None) -> None:
    candidate = Candidate.objects.select_for_update().select_related("job").get(pk=candidate_id)
    _require(permissions.can_edit_candidate(actor, candidate))
    if expected_version is not None and candidate.version != expected_version:
        raise StaleVersion(f"{candidate.full_name} changed since you loaded it. Reload first.")
    AuditLog.objects.create(
        actor=actor, action=AuditLog.Action.DELETE, via=AuditLog.Via.UI, entity_type="candidate",
        entity_id=candidate.pk, entity_label=candidate.full_name, before=snapshot(candidate), after=None,
    )
    candidate.delete()


def job_snapshot(job: Job) -> dict:
    return {
        "title": job.title, "team": job.team, "location": job.location, "status": job.status,
        "recruiter_id": job.recruiter_id, "hiring_manager_id": job.hiring_manager_id,
    }


def audit_job(actor, action: str, job: Job, before: dict | None):
    AuditLog.objects.create(
        actor=actor, action=action, via=AuditLog.Via.UI, entity_type="job", entity_id=job.pk,
        entity_label=job.title, before=before, after=job_snapshot(job) if action != "delete" else None,
    )


def filter_join_within(qs, days: int):
    """Candidates who can start within `days` days: a known date wins, otherwise notice period."""
    cutoff = timezone.localdate() + timedelta(days=days)
    return qs.filter(
        Q(available_from__isnull=False, available_from__lte=cutoff)
        | Q(available_from__isnull=True, notice_period_days__isnull=False, notice_period_days__lte=days)
    )
