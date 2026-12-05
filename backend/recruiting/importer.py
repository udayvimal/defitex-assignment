"""CSV import in two steps: preview (clean + report, writes nothing) then commit.

The recruiter sees exactly what will be imported, fixed, merged and rejected
before a single row lands in the database: the same "human approves the
change" idea the assistant follows.
"""
from django.db import transaction

from actions.models import AuditLog
from core import permissions
from core.errors import Conflict, DomainError, PermissionDenied
from recruiting import csv_cleaner, services
from recruiting.models import Candidate, ImportReport, Job


def preview(*, content: bytes, filename: str, actor) -> ImportReport:
    decision = permissions.can_write_anything(actor)
    if not decision:
        raise PermissionDenied(decision.reason)
    jobs = dict(Job.objects.filter(status=Job.Status.OPEN).values_list("title", "id"))
    try:
        results = csv_cleaner.clean_csv(content, jobs)
    except csv_cleaner.CleanError as exc:
        raise DomainError(f"Could not read the CSV: {exc}")

    existing = set(
        Candidate.objects.filter(email__in=[r.data["email"] for r in results if r.data])
        .values_list("email", flat=True)
    )
    job_by_id = {j.id: j for j in Job.objects.filter(id__in=jobs.values())}
    for r in results:
        if not r.data:
            continue
        if r.data["email"] in existing:
            r.status, r.data = "rejected", None
            r.errors.append("already in the system (same email); edit the existing record instead")
            continue
        job_ok = permissions.can_manage_job(actor, job_by_id[r.data["job"]])
        if not job_ok:
            r.status, r.data = "rejected", None
            r.errors.append(job_ok.reason)

    return ImportReport.objects.create(
        filename=filename[:200], uploaded_by=actor,
        summary=csv_cleaner.summarize(results), rows=[r.as_dict() for r in results],
    )


@transaction.atomic
def commit(*, report_id: int, actor) -> ImportReport:
    report = ImportReport.objects.select_for_update().get(pk=report_id)
    if report.uploaded_by_id != actor.pk:
        raise PermissionDenied("Only the person who uploaded this file can import it.")
    if report.committed:
        raise Conflict("This file was already imported.", report_id=report.pk)

    created = []
    for row in report.rows:
        if row["status"] in ("ok", "fixed", "merged") and row["data"]:
            candidate = services.create_candidate(data=row["data"], actor=actor, via=AuditLog.Via.IMPORT)
            row["candidate_id"] = candidate.pk
            created.append(candidate.pk)

    report.committed = True
    report.summary = {**report.summary, "imported": len(created)}
    report.save()
    AuditLog.objects.create(
        actor=actor, action=AuditLog.Action.IMPORT, via=AuditLog.Via.IMPORT, entity_type="import",
        entity_id=report.pk, entity_label=report.filename, before=None,
        after={"imported": len(created), "candidate_ids": created},
    )
    return report
