"""Tools the assistant can call."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from core.models import User
from policies import search as policy_search
from recruiting.models import Candidate, Job, Stage
from recruiting.services import filter_join_within

MAX_RESULTS = 25
MAX_PROPOSALS_PER_TURN = 5
CLOSED_STAGES = (Stage.HIRED, Stage.REJECTED)


class ToolError(Exception):
    """Shown to the model as the tool result so it can correct itself."""


@dataclass
class ToolContext:
    user: User
    sources: dict[str, dict] = field(default_factory=dict)
    proposals: list = field(default_factory=list)

    def cite(self, kind: str, obj_id: int, label: str, **extra) -> str:
        key = f"{kind}{obj_id}"
        self.sources.setdefault(key, {"id": key, "type": _KINDS[kind], "object_id": obj_id, "label": label, **extra})
        return key


_KINDS = {"C": "candidate", "J": "job", "P": "policy"}


def _candidate_summary(c: Candidate, ctx: ToolContext) -> dict:
    join = c.earliest_join_date()
    return {
        "source": ctx.cite("C", c.id, c.full_name),
        "name": c.full_name,
        "job": c.job.title,
        "stage": c.stage,
        "notice_period_days": c.notice_period_days,
        "available_from": c.available_from.isoformat() if c.available_from else None,
        "earliest_join_date": join.isoformat() if join else None,
        "expected_ctc_lpa": float(c.expected_ctc_lpa) if c.expected_ctc_lpa is not None else None,
        "experience_years": float(c.experience_years) if c.experience_years is not None else None,
        "location": c.location,
        "skills": c.skills,
    }


def search_candidates(
    ctx: ToolContext,
    query: str = "",
    job_id: int | None = None,
    stages: list[str] | None = None,
    join_within_days: int | None = None,
    max_expected_ctc_lpa: float | None = None,
    min_experience_years: float | None = None,
    limit: int = 10,
) -> dict:
    qs = Candidate.objects.select_related("job")
    if query:
        for word in query.split()[:5]:
            qs = qs.filter(
                Q(full_name__icontains=word)
                | Q(skills__icontains=word)
                | Q(current_company__icontains=word)
                | Q(location__icontains=word)
                | Q(email__icontains=word)
            )
    if job_id:
        qs = qs.filter(job_id=job_id)
    if stages:
        unknown = set(stages) - set(Stage.values)
        if unknown:
            raise ToolError(f"Unknown stage(s) {sorted(unknown)}. Valid: {Stage.values}")
        qs = qs.filter(stage__in=stages)
    else:
        qs = qs.exclude(stage__in=CLOSED_STAGES)
    if join_within_days is not None:
        qs = filter_join_within(qs, int(join_within_days))
    if max_expected_ctc_lpa is not None:
        qs = qs.filter(expected_ctc_lpa__lte=max_expected_ctc_lpa)
    if min_experience_years is not None:
        qs = qs.filter(experience_years__gte=min_experience_years)
    total = qs.count()
    limit = max(1, min(int(limit or 10), MAX_RESULTS))
    if join_within_days is not None:
        far = timezone.localdate() + timedelta(days=3650)
        ordered = sorted(qs, key=lambda c: (c.earliest_join_date() or far, c.full_name))[:limit]
    else:
        ordered = qs.order_by("full_name")[:limit]
    rows = [_candidate_summary(c, ctx) for c in ordered]
    return {
        "total_matches": total,
        "returned": len(rows),
        "stages_searched": stages or [s for s in Stage.values if s not in CLOSED_STAGES],
        "candidates": rows,
    }


def get_candidate(ctx: ToolContext, candidate_id: int) -> dict:
    try:
        c = Candidate.objects.select_related("job", "job__recruiter", "job__hiring_manager").get(pk=candidate_id)
    except Candidate.DoesNotExist:
        raise ToolError(f"No candidate with id {candidate_id}.")
    data = _candidate_summary(c, ctx)
    data.update(
        {
            "candidate_id": c.id,
            "version": c.version,
            "email": c.email,
            "phone": c.phone,
            "current_company": c.current_company,
            "source_channel": c.source,
            "job_id": c.job_id,
            "job_recruiter": c.job.recruiter.display_name if c.job.recruiter else None,
            "job_hiring_manager": c.job.hiring_manager.display_name if c.job.hiring_manager else None,
            "untrusted_notes": c.notes,
            "stage_history": [
                {"from": e.from_stage, "to": e.to_stage, "at": e.created_at.date().isoformat()}
                for e in c.stage_events.all()[:10]
            ],
        }
    )
    return data


def list_jobs(ctx: ToolContext, status: str | None = None) -> dict:
    qs = Job.objects.select_related("recruiter", "hiring_manager")
    if status:
        qs = qs.filter(status=status)
    counts: dict[int, dict] = {}
    for row in Candidate.objects.values("job_id", "stage").annotate(n=Count("id")):
        counts.setdefault(row["job_id"], {})[row["stage"]] = row["n"]
    return {
        "jobs": [
            {
                "source": ctx.cite("J", j.id, j.title),
                "job_id": j.id,
                "title": j.title,
                "team": j.team,
                "location": j.location,
                "status": j.status,
                "recruiter": j.recruiter.display_name if j.recruiter else None,
                "hiring_manager": j.hiring_manager.display_name if j.hiring_manager else None,
                "candidates_by_stage": counts.get(j.id, {}),
            }
            for j in qs
        ]
    }


def pipeline_stats(ctx: ToolContext, job_id: int | None = None) -> dict:
    qs = Candidate.objects.all()
    if job_id:
        job = Job.objects.filter(pk=job_id).first()
        if job is None:
            raise ToolError(f"No job with id {job_id}.")
        ctx.cite("J", job.id, job.title)
        qs = qs.filter(job_id=job_id)
    else:
        for job in Job.objects.all():
            ctx.cite("J", job.id, job.title)
    by_stage = {s: 0 for s in Stage.values}
    by_stage.update(dict(qs.values_list("stage").annotate(n=Count("id"))))
    stale_cutoff = timezone.now() - timedelta(days=14)
    stuck = qs.exclude(stage__in=[Stage.HIRED, Stage.REJECTED]).filter(updated_at__lt=stale_cutoff).count()
    return {
        "scope": f"job {job_id}" if job_id else "all jobs",
        "total": sum(by_stage.values()),
        "by_stage": by_stage,
        "open_candidates_unchanged_14_days": stuck,
        "sources": [k for k in ctx.sources if k.startswith("J")],
    }


def search_policy(ctx: ToolContext, query: str) -> dict:
    hits = policy_search.search(query, limit=4)
    if not hits:
        return {"matches": [], "note": "No policy text matches this question."}
    return {
        "matches": [
            {
                "source": ctx.cite("P", h.chunk.id, f"{h.chunk.section}", document_id=h.chunk.document_id),
                "document": h.chunk.document.title,
                "section": h.chunk.section,
                "text": h.chunk.text,
                "relevance": h.score,
            }
            for h in hits
        ]
    }


def _propose(ctx: ToolContext, candidate_id: int, kind: str, changes: dict, reason: str) -> dict:
    from actions import services as actions

    if len(ctx.proposals) >= MAX_PROPOSALS_PER_TURN:
        raise ToolError(
            f"At most {MAX_PROPOSALS_PER_TURN} changes can be proposed per message. "
            "Ask the user to confirm these first."
        )
    try:
        action = actions.propose(
            user=ctx.user, candidate_id=int(candidate_id), kind=kind, changes=changes, reason=reason or ""
        )
    except actions.ProposalRefused as exc:
        raise ToolError(f"Not allowed: {exc.message}")
    ctx.proposals.append(action)
    return {
        "source": ctx.cite("C", action.candidate_id, action.candidate.full_name),
        "proposal_id": action.id,
        "status": "waiting_for_human_approval",
        "summary": actions.describe(action),
        "note": "Nothing has changed yet. The user sees an Approve / Reject card.",
    }


def propose_stage_change(ctx: ToolContext, candidate_id: int, to_stage: str, reason: str = "") -> dict:
    return _propose(ctx, candidate_id, "move_stage", {"stage": to_stage}, reason)


def propose_update(
    ctx: ToolContext,
    candidate_id: int,
    notice_period_days: int | None = None,
    available_from: str | None = None,
    expected_ctc_lpa: float | None = None,
    reason: str = "",
) -> dict:
    changes = {
        k: v
        for k, v in {
            "notice_period_days": notice_period_days,
            "available_from": available_from,
            "expected_ctc_lpa": expected_ctc_lpa,
        }.items()
        if v is not None
    }
    if not changes:
        raise ToolError("Give at least one field to change.")
    return _propose(ctx, candidate_id, "update", changes, reason)


def propose_note(ctx: ToolContext, candidate_id: int, note: str) -> dict:
    return _propose(ctx, candidate_id, "add_note", {"note": note}, "")


READ_TOOLS = {
    "search_candidates": search_candidates,
    "get_candidate": get_candidate,
    "list_jobs": list_jobs,
    "pipeline_stats": pipeline_stats,
    "search_policy": search_policy,
}
WRITE_TOOLS = {
    "propose_stage_change": propose_stage_change,
    "propose_update": propose_update,
    "propose_note": propose_note,
}
ALL_TOOLS = {**READ_TOOLS, **WRITE_TOOLS}

SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_candidates",
            "description": "Find candidates by filters. Use join_within_days for 'who can join soon' style questions. "
            "Without `stages`, only active candidates are searched (Hired and Rejected are "
            "excluded); pass stages explicitly to include them. Returns summaries; call "
            "get_candidate for notes and history.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Words to match in name, skills, company, location or email.",
                    },
                    "job_id": {"type": "integer"},
                    "stages": {"type": "array", "items": {"type": "string", "enum": Stage.values}},
                    "join_within_days": {
                        "type": "integer",
                        "description": "Can start within this many days from today.",
                    },
                    "max_expected_ctc_lpa": {"type": "number"},
                    "min_experience_years": {"type": "number"},
                    "limit": {"type": "integer", "description": f"Max rows, 1-{MAX_RESULTS}. Default 10."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_candidate",
            "description": "Full record of one candidate: contact, notes, stage history, current version.",
            "parameters": {
                "type": "object",
                "properties": {"candidate_id": {"type": "integer"}},
                "required": ["candidate_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_jobs",
            "description": "All jobs with recruiter, hiring manager and candidate counts per stage.",
            "parameters": {"type": "object", "properties": {"status": {"type": "string", "enum": ["open", "closed"]}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pipeline_stats",
            "description": "Counts of candidates per stage, for one job or all jobs.",
            "parameters": {"type": "object", "properties": {"job_id": {"type": "integer"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policy",
            "description": "Search the uploaded hiring policy documents. Use for any question about rules, "
            "approvals, notice periods, offers, referrals or what a term means.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_stage_change",
            "description": "Propose moving a candidate to another hiring stage. Does NOT change anything: the user "
            "must approve it. Stages move one step at a time (applied > screening > interview > "
            "offer > hired), or to rejected.",
            "parameters": {
                "type": "object",
                "properties": {
                    "candidate_id": {"type": "integer"},
                    "to_stage": {"type": "string", "enum": Stage.values},
                    "reason": {"type": "string", "description": "Short reason shown on the approval card."},
                },
                "required": ["candidate_id", "to_stage"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_update",
            "description": "Propose updating a candidate's notice period, joining date or expected CTC. Does NOT "
            "change anything until the user approves. Contact details cannot be changed here.",
            "parameters": {
                "type": "object",
                "properties": {
                    "candidate_id": {"type": "integer"},
                    "notice_period_days": {"type": "integer"},
                    "available_from": {"type": "string", "description": "YYYY-MM-DD"},
                    "expected_ctc_lpa": {"type": "number"},
                    "reason": {"type": "string"},
                },
                "required": ["candidate_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_note",
            "description": "Propose adding a note to a candidate (e.g. interview feedback). Needs user approval.",
            "parameters": {
                "type": "object",
                "properties": {
                    "candidate_id": {"type": "integer"},
                    "note": {"type": "string"},
                },
                "required": ["candidate_id", "note"],
            },
        },
    },
]


def describe_call(name: str, args: dict) -> str:
    """Human-readable step label for the chat UI ("Searching candidates…")."""
    if name == "search_candidates":
        bits = [
            f"'{args['query']}'" if args.get("query") else "",
            f"join within {args['join_within_days']} days" if args.get("join_within_days") is not None else "",
            f"stage {', '.join(args['stages'])}" if args.get("stages") else "",
        ]
        detail = ", ".join(b for b in bits if b)
        return f"Searching candidates{f' ({detail})' if detail else ''}"
    if name in WRITE_TOOLS:
        return "Preparing a change for your approval"
    return {
        "get_candidate": f"Opening candidate #{args.get('candidate_id')}",
        "list_jobs": "Listing jobs",
        "pipeline_stats": "Counting the pipeline",
        "search_policy": f"Searching the policy for '{args.get('query', '')}'",
    }.get(name, f"Running {name}")


def describe_result(name: str, result: dict) -> str:
    if "error" in result:
        return f"Error: {result['error']}"
    if name == "search_candidates":
        return f"Found {result['total_matches']} candidate(s)"
    if name == "search_policy":
        n = len(result["matches"])
        return f"Found {n} policy clause(s)" if n else "Nothing in the policy"
    if name == "list_jobs":
        return f"{len(result['jobs'])} job(s)"
    if name == "get_candidate":
        return f"{result['name']} · {result['stage']}"
    if name == "pipeline_stats":
        return f"{result['total']} candidate(s)"
    if name in WRITE_TOOLS:
        return f"Waiting for your approval: {result['summary']}"
    return "Done"
