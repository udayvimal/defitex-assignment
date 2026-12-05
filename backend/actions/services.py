"""Propose -> approve/reject -> undo. The safety gate for every change the assistant suggests.

Guarantees, each covered by tests:
  * The assistant can only *propose*. The only code path that applies a
    proposal is `approve`, called from an HTTP endpoint by a signed-in human.
  * `approve` needs the proposal's single-use token. The token goes to the
    browser, never to the model.
  * Permissions are checked when proposing AND again when approving (roles may
    have changed in between).
  * If the record changed after the proposal (version mismatch), approval
    fails with STALE instead of overwriting newer data.
  * Approving twice (double click, retry) returns the first result and does
    not write twice.
  * Every executed change can be undone from the audit log.
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from actions.models import AuditLog, PendingAction
from core import permissions
from core.errors import Conflict, DomainError, PermissionDenied, StaleVersion
from recruiting import services as recruiting
from recruiting.models import Candidate, Stage

MAX_NOTE_CHARS = 1000


class ProposalRefused(DomainError):
    """The proposal itself is not allowed; the message goes back to the model."""


def _current_values(candidate: Candidate, fields) -> dict:
    snap = recruiting.snapshot(candidate)
    return {f: snap[f] for f in fields}


@transaction.atomic
def propose(*, user, candidate_id: int, kind: str, changes: dict, reason: str = "") -> PendingAction:
    candidate = Candidate.objects.select_related("job").filter(pk=candidate_id).first()
    if candidate is None:
        raise ProposalRefused(f"No candidate with id {candidate_id}.")

    if kind == PendingAction.Kind.ADD_NOTE:
        note = str(changes.get("note", "")).strip()
        if not note:
            raise ProposalRefused("The note is empty.")
        if len(note) > MAX_NOTE_CHARS:
            raise ProposalRefused(f"Notes are limited to {MAX_NOTE_CHARS} characters.")
        stamp = timezone.localdate().strftime("%d %b %Y")
        line = f"[{stamp}, {user.display_name} via assistant] {note}"
        changes = {"notes": f"{candidate.notes}\n{line}".strip()}

    if not changes:
        raise ProposalRefused("Nothing to change.")
    decision = permissions.can_agent_change(user, candidate, changes)
    if not decision:
        raise ProposalRefused(decision.reason)

    # Validate values exactly like the API would, without saving anything.
    try:
        validated = recruiting.validate_changes(candidate, changes)
    except DomainError as exc:
        raise ProposalRefused(exc.message)
    if "stage" in validated and validated["stage"] != candidate.stage:
        try:
            recruiting.check_transition(candidate.stage, validated["stage"])
        except DomainError as exc:
            raise ProposalRefused(exc.message)

    before = _current_values(candidate, changes)
    after = {f: recruiting._jsonable(validated.get(f)) for f in changes}
    if before == after:
        raise ProposalRefused("The record already has these values; nothing to change.")

    action = PendingAction.objects.create(
        kind=kind, candidate=candidate, base_version=candidate.version, before=before, changes=after,
        reason=reason[:300], proposed_by=user, approval_token=secrets.token_urlsafe(32),
        expires_at=timezone.now() + timedelta(minutes=settings.PENDING_ACTION_TTL_MINUTES),
    )
    AuditLog.objects.create(
        actor=user, action=AuditLog.Action.PROPOSE, via=AuditLog.Via.AGENT, entity_type="candidate",
        entity_id=candidate.pk, entity_label=candidate.full_name, before=before, after=after,
        pending_action=action,
    )
    return action


def _lock(action_id: int, user) -> PendingAction:
    action = PendingAction.objects.select_for_update().select_related("candidate").filter(pk=action_id).first()
    if action is None:
        raise DomainError(f"Proposal #{action_id} does not exist.")
    if action.proposed_by_id != user.pk:
        raise PermissionDenied("Only the person who asked for this change can approve or reject it.")
    return action


def _check_token(action: PendingAction, token: str | None):
    if not token or not secrets.compare_digest(str(token), action.approval_token):
        raise PermissionDenied("Missing or invalid approval token.")


def _finish(action: PendingAction, status: str, user, error: str = ""):
    action.status = status
    action.decided_by = user
    action.decided_at = timezone.now()
    action.error = error[:300]
    action.save()


def approve(*, action_id: int, token: str | None, user) -> tuple[PendingAction, bool]:
    """Apply the proposal. Returns (action, already_done).

    A failed approval still records why (STALE / EXPIRED / FAILED), so the
    error is raised only after that status is committed.
    """
    with transaction.atomic():
        action = _lock(action_id, user)
        _check_token(action, token)
        if action.status == PendingAction.Status.EXECUTED:
            return action, True  # idempotent: a double click does not write twice
        if action.status != PendingAction.Status.PROPOSED:
            error = Conflict(f"This proposal is {action.get_status_display().lower()}.", status=action.status)
        elif timezone.now() > action.expires_at:
            _finish(action, PendingAction.Status.EXPIRED, user)
            error = Conflict("This proposal expired. Ask the assistant again.", status=action.status)
        else:
            try:
                recruiting.update_candidate(
                    candidate_id=action.candidate_id, changes=action.changes, actor=user,
                    expected_version=action.base_version, via=AuditLog.Via.AGENT, pending_action=action,
                )
            except StaleVersion:
                _finish(action, PendingAction.Status.STALE, user, "Record changed after the proposal.")
                error = StaleVersion(
                    "This record changed after the assistant proposed the change. Ask it to re-propose.",
                    status=action.status,
                )
            except PermissionDenied as exc:
                _finish(action, PendingAction.Status.FAILED, user, exc.message)
                error = PermissionDenied(exc.message, status=action.status)
            else:
                _finish(action, PendingAction.Status.EXECUTED, user)
                return action, False
    raise error


@transaction.atomic
def reject(*, action_id: int, token: str | None, user) -> PendingAction:
    action = _lock(action_id, user)
    _check_token(action, token)
    if action.status == PendingAction.Status.REJECTED:
        return action
    if action.status != PendingAction.Status.PROPOSED:
        raise Conflict(f"This proposal is already {action.get_status_display().lower()}.", status=action.status)
    _finish(action, PendingAction.Status.REJECTED, user)
    AuditLog.objects.create(
        actor=user, action=AuditLog.Action.REJECT, via=AuditLog.Via.AGENT, entity_type="candidate",
        entity_id=action.candidate_id, entity_label=action.candidate.full_name,
        before=action.before, after=action.changes, pending_action=action,
    )
    return action


@transaction.atomic
def undo(*, entry_id: int, user) -> AuditLog:
    """Restore the 'before' values of an executed candidate update."""
    entry = AuditLog.objects.select_for_update().filter(pk=entry_id).first()
    if entry is None:
        raise DomainError(f"Audit entry #{entry_id} does not exist.")
    if entry.entity_type != "candidate" or entry.action not in (AuditLog.Action.UPDATE,):
        raise DomainError("Only candidate updates can be undone.")
    if AuditLog.objects.filter(undo_of=entry).exists():
        raise Conflict("This change was already undone.")
    if not Candidate.objects.filter(pk=entry.entity_id).exists():
        raise Conflict("The candidate no longer exists.")

    restore = {k: v for k, v in entry.before.items() if k != "version"}
    if "job_id" in restore:
        restore["job"] = restore.pop("job_id")
    try:
        _, undo_entry = recruiting.update_candidate(
            candidate_id=entry.entity_id, changes=restore, actor=user,
            expected_version=entry.after["version"], enforce_transitions=False,
            action=AuditLog.Action.UNDO, undo_of=entry, pending_action=entry.pending_action,
        )
    except StaleVersion:
        raise StaleVersion("The candidate changed again after this edit. Undo the later change first.")
    if entry.pending_action_id:
        PendingAction.objects.filter(pk=entry.pending_action_id).update(status=PendingAction.Status.UNDONE)
    return undo_entry


def describe(action: PendingAction) -> str:
    """One line for the model: what was proposed (no token)."""
    name = action.candidate.full_name
    if action.kind == PendingAction.Kind.MOVE_STAGE:
        return f"Move {name} from {Stage(action.before['stage']).label} to {Stage(action.changes['stage']).label}"
    if action.kind == PendingAction.Kind.ADD_NOTE:
        return f"Add a note to {name}"
    fields = ", ".join(f"{k}: {action.before[k]} -> {v}" for k, v in action.changes.items())
    return f"Update {name}: {fields}"
