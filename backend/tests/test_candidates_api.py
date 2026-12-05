from datetime import timedelta

import pytest
from django.utils import timezone

from actions.models import AuditLog
from recruiting.models import Candidate, StageEvent

URL = "/api/candidates/"


def payload(job, **extra):
    return {"full_name": "Tara Sen", "email": "Tara@Example.com", "job": job.id, "phone": "98300 98300",
            "notice_period_days": 15, **extra}


# ------------------------------------------------------------------- create
def test_recruiter_creates_candidate_on_own_job(client_for, jobs):
    res = client_for("riya").post(URL, payload(jobs["backend"]), format="json")
    assert res.status_code == 201, res.data
    assert res.data["email"] == "tara@example.com"
    assert res.data["phone"] == "9830098300"
    assert res.data["version"] == 1
    assert AuditLog.objects.filter(action="create", entity_id=res.data["id"]).exists()
    assert StageEvent.objects.filter(candidate_id=res.data["id"], to_stage="applied").exists()


def test_recruiter_cannot_create_on_someone_elses_job(client_for, jobs):
    res = client_for("riya").post(URL, payload(jobs["design"]), format="json")
    assert res.status_code == 403
    assert "not assigned" in res.data["detail"]


def test_viewer_cannot_create(client_for, jobs):
    assert client_for("guest").post(URL, payload(jobs["backend"]), format="json").status_code == 403


def test_unauthenticated_is_rejected(jobs):
    from rest_framework.test import APIClient
    assert APIClient().get(URL).status_code == 401


@pytest.mark.parametrize("field, value", [
    ("email", "not-an-email"), ("notice_period_days", 500), ("expected_ctc_lpa", -1),
    ("phone", "12ab"), ("full_name", "A"), ("experience_years", 99),
])
def test_validation_errors(client_for, jobs, field, value):
    res = client_for("riya").post(URL, payload(jobs["backend"], **{field: value}), format="json")
    assert res.status_code == 400
    assert field in res.data["fields"]


def test_duplicate_email_is_rejected(client_for, jobs, candidate):
    res = client_for("riya").post(URL, payload(jobs["backend"], email="AARAV@example.com"), format="json")
    assert res.status_code == 400 and "email" in res.data["fields"]


# ------------------------------------------------------------- read / filter
def test_list_search_and_filters(client_for, candidate, design_candidate):
    client = client_for("guest")  # viewers can read everything
    assert client.get(URL).data["count"] == 2
    assert client.get(URL, {"q": "nisha"}).data["count"] == 1
    assert client.get(URL, {"stage": "screening,offer"}).data["results"][0]["full_name"] == "Aarav Sharma"


def test_join_within_days_uses_available_from_over_notice(client_for, candidate, design_candidate):
    # Aarav: 30 days notice. Nisha: immediate. Give Aarav a known date 5 days out.
    candidate.available_from = timezone.localdate() + timedelta(days=5)
    candidate.save()
    names = [c["full_name"] for c in client_for("guest").get(URL, {"join_within_days": 7}).data["results"]]
    assert names == ["Aarav Sharma", "Nisha Reddy"]
    names = [c["full_name"] for c in client_for("guest").get(URL, {"join_within_days": 2}).data["results"]]
    assert names == ["Nisha Reddy"]


# ------------------------------------------------------------------- update
def test_update_bumps_version_and_audits(client_for, candidate):
    res = client_for("riya").patch(f"{URL}{candidate.id}/", {"notes": "Great call", "version": 1}, format="json")
    assert res.status_code == 200
    assert res.data["version"] == 2
    entry = AuditLog.objects.get(action="update", entity_id=candidate.id)
    assert entry.before["notes"] == "" and entry.after["notes"] == "Great call"
    assert entry.before["version"] == 1 and entry.after["version"] == 2


def test_stale_version_returns_409(client_for, candidate):
    client = client_for("riya")
    client.patch(f"{URL}{candidate.id}/", {"notes": "first", "version": 1}, format="json")
    res = client.patch(f"{URL}{candidate.id}/", {"notes": "second", "version": 1}, format="json")
    assert res.status_code == 409
    assert res.data["error"] == "stale_version"
    assert Candidate.objects.get(pk=candidate.id).notes == "first"


def test_update_without_version_is_refused(client_for, candidate):
    res = client_for("riya").patch(f"{URL}{candidate.id}/", {"notes": "x"}, format="json")
    assert res.status_code == 400


def test_no_op_update_does_not_bump_version(client_for, candidate):
    res = client_for("riya").patch(f"{URL}{candidate.id}/", {"notice_period_days": 30, "version": 1}, format="json")
    assert res.data["version"] == 1
    assert not AuditLog.objects.filter(action="update").exists()


def test_recruiter_cannot_edit_other_recruiters_candidate(client_for, design_candidate):
    res = client_for("riya").patch(f"{URL}{design_candidate.id}/", {"notes": "x", "version": 1}, format="json")
    assert res.status_code == 403


# ------------------------------------------------------------------- stages
def move(client, cand, to, version=1):
    return client.post(f"{URL}{cand.id}/move/", {"to_stage": to, "version": version}, format="json")


def test_move_to_next_stage_records_history(client_for, candidate):
    client = client_for("riya")
    res = move(client, candidate, "interview")
    assert res.status_code == 200 and res.data["stage"] == "interview"
    history = client.get(f"{URL}{candidate.id}/history/").data
    assert history[0]["from_stage"] == "screening" and history[0]["to_stage"] == "interview"


def test_skipping_stages_is_refused(client_for, candidate):
    res = move(client_for("riya"), candidate, "offer")
    assert res.status_code == 400 and res.data["error"] == "invalid_transition"


def test_only_hiring_manager_can_hire(client_for, candidate):
    candidate.stage = "offer"
    candidate.save()
    assert move(client_for("riya"), candidate, "hired").status_code == 403
    assert move(client_for("arjun"), candidate, "hired").status_code == 200


def test_rejected_can_be_reopened_and_hired_is_final(client_for, candidate):
    client = client_for("arjun")
    assert move(client, candidate, "rejected").status_code == 200
    assert move(client, candidate, "applied", version=2).status_code == 200
    candidate.refresh_from_db()
    candidate.stage = "hired"
    candidate.save()
    assert move(client, candidate, "rejected", version=candidate.version).status_code == 400


def test_unknown_stage(client_for, candidate):
    assert move(client_for("riya"), candidate, "on_hold").status_code == 400


# ------------------------------------------------------------------- delete
def test_delete_keeps_snapshot_in_audit(client_for, candidate):
    res = client_for("riya").delete(f"{URL}{candidate.id}/?version=1")
    assert res.status_code == 204
    entry = AuditLog.objects.get(action="delete")
    assert entry.before["email"] == "aarav@example.com"


def test_viewer_cannot_delete(client_for, candidate):
    assert client_for("guest").delete(f"{URL}{candidate.id}/?version=1").status_code == 403


# --------------------------------------------------------------------- jobs
def test_jobs_list_has_stage_counts(client_for, candidate, design_candidate):
    data = client_for("guest").get("/api/jobs/").data
    backend = next(j for j in data if j["title"] == "Senior Backend Engineer")
    assert backend["stage_counts"]["screening"] == 1 and backend["stage_counts"]["hired"] == 0


def test_recruiter_creating_job_becomes_its_recruiter(client_for, users):
    res = client_for("riya").post("/api/jobs/", {"title": "Data Analyst"}, format="json")
    assert res.status_code == 201 and res.data["recruiter"] == users["riya"].id


def test_job_with_candidates_cannot_be_deleted(client_for, candidate):
    assert client_for("riya").delete(f"/api/jobs/{candidate.job_id}/").status_code == 409


def test_health_is_public(db):
    from rest_framework.test import APIClient
    res = APIClient().get("/health")
    assert res.status_code == 200 and res.data["db"]["ok"] is True
