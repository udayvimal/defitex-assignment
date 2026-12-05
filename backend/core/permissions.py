"""Who may change what. This is the only place these rules live.

The REST API, the agent's proposal step and the approval step all call these
functions, so the rules cannot drift between the UI and the chatbot.

Rules (kept deliberately small so they can be explained in one breath):
  * Viewers change nothing.
  * Recruiters and hiring managers may only touch candidates on jobs they are
    assigned to (job.recruiter or job.hiring_manager).
  * Only a hiring manager may move someone to Hired.
  * Only a fixed list of candidate fields is editable. The assistant gets an
    even smaller list (AGENT_EDITABLE_FIELDS): no names, emails or phones.
"""
from __future__ import annotations

from dataclasses import dataclass

from core.models import User

# Fields anyone allowed to edit a candidate may change.
EDITABLE_CANDIDATE_FIELDS = frozenset(
    {
        "full_name",
        "source",
        "email",
        "phone",
        "location",
        "current_company",
        "skills",
        "experience_years",
        "notice_period_days",
        "available_from",
        "expected_ctc_lpa",
        "notes",
    }
)

# The agent may propose changes to a smaller set: no contact details, because a
# chatbot rewriting someone's email is the classic way data quietly goes wrong.
AGENT_EDITABLE_FIELDS = frozenset(
    {"notice_period_days", "available_from", "expected_ctc_lpa", "notes", "stage"}
)

HIRING_MANAGER_ONLY_STAGES = frozenset({"hired"})


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""

    def __bool__(self) -> bool:  # lets callers write `if not decision:`
        return self.allowed


ALLOW = Decision(True)


def _is_member(user: User, job) -> bool:
    return job is not None and user.pk in (job.recruiter_id, job.hiring_manager_id)


def can_write_anything(user: User) -> Decision:
    if not user.is_authenticated:
        return Decision(False, "You need to sign in.")
    if user.role == User.Role.VIEWER:
        return Decision(False, "Viewers have read-only access.")
    return ALLOW


def can_manage_job(user: User, job) -> Decision:
    base = can_write_anything(user)
    if not base:
        return base
    if job is not None and job.pk and not _is_member(user, job):
        return Decision(False, f"You are not assigned to the job '{job.title}'.")
    return ALLOW


def can_edit_candidate(user: User, candidate, fields=None) -> Decision:
    base = can_write_anything(user)
    if not base:
        return base
    if not _is_member(user, candidate.job):
        return Decision(
            False, f"You are not assigned to the job '{candidate.job.title}' for {candidate.full_name}."
        )
    if fields is not None:
        blocked = sorted(set(fields) - EDITABLE_CANDIDATE_FIELDS - {"stage"})
        if blocked:
            return Decision(False, f"These fields cannot be changed here: {', '.join(blocked)}.")
    return ALLOW


def can_move_stage(user: User, candidate, to_stage: str) -> Decision:
    base = can_edit_candidate(user, candidate)
    if not base:
        return base
    if to_stage in HIRING_MANAGER_ONLY_STAGES and user.role != User.Role.HIRING_MANAGER:
        return Decision(False, "Only a hiring manager can mark a candidate as Hired.")
    return ALLOW


def can_agent_change(user: User, candidate, changes: dict) -> Decision:
    """Checked when the agent *proposes* and again when a human *approves*."""
    blocked = sorted(set(changes) - AGENT_EDITABLE_FIELDS)
    if blocked:
        return Decision(False, f"The assistant is not allowed to change: {', '.join(blocked)}.")
    if "stage" in changes:
        decision = can_move_stage(user, candidate, changes["stage"])
        if not decision:
            return decision
    return can_edit_candidate(user, candidate, fields=[f for f in changes if f != "stage"])
