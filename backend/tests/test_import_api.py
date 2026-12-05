from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from actions.models import AuditLog
from recruiting.models import Candidate

CSV = b"""Candidate Name,Email ID,Applied For,Current Status,Notice Period
Aarav Sharma,aarav@example.com,Sr. Backend Engg,shortlisted,1 month
Nisha Reddy,nisha@example.com,Product Designer,Interview,Immediate
Bad Row,not-an-email,Senior Backend Engineer,Applied,30 days
Old Job,old@example.com,QA Engineer,Applied,30 days
"""


def upload(client, content=CSV):
    return client.post("/api/imports/", {"file": SimpleUploadedFile("c.csv", content)}, format="multipart")


def test_preview_writes_nothing_and_explains_every_row(client_for, jobs):
    res = upload(client_for("arjun"))
    assert res.status_code == 201
    assert Candidate.objects.count() == 0
    statuses = {r["label"]: r["status"] for r in res.data["rows"]}
    assert statuses == {"Aarav Sharma": "fixed", "Nisha Reddy": "fixed", "Bad Row": "rejected", "Old Job": "rejected"}
    assert res.data["summary"]["importable"] == 2


def test_commit_imports_through_the_write_path(client_for, jobs):
    client = client_for("arjun")
    report = upload(client).data
    res = client.post(f"/api/imports/{report['id']}/commit/")
    assert res.status_code == 200 and res.data["summary"]["imported"] == 2
    aarav = Candidate.objects.get(email="aarav@example.com")
    assert aarav.stage == "screening" and aarav.notice_period_days == 30
    assert AuditLog.objects.filter(action="create", via="import").count() == 2
    assert AuditLog.objects.filter(action="import").count() == 1


def test_commit_twice_is_refused(client_for, jobs):
    client = client_for("arjun")
    report = upload(client).data
    client.post(f"/api/imports/{report['id']}/commit/")
    res = client.post(f"/api/imports/{report['id']}/commit/")
    assert res.status_code == 409
    assert Candidate.objects.count() == 2


def test_recruiter_rows_for_other_jobs_are_rejected(client_for, jobs):
    res = upload(client_for("riya"))  # riya owns backend, not design
    nisha = next(r for r in res.data["rows"] if r["label"] == "Nisha Reddy")
    assert nisha["status"] == "rejected" and "not assigned" in nisha["errors"][0]


def test_existing_email_is_rejected_not_overwritten(client_for, candidate):
    res = upload(client_for("arjun"))
    aarav = next(r for r in res.data["rows"] if r["label"] == "Aarav Sharma")
    assert aarav["status"] == "rejected"


def test_viewer_cannot_import(client_for, jobs):
    assert upload(client_for("guest")).status_code == 403


def test_only_uploader_can_commit(client_for, jobs):
    report = upload(client_for("arjun")).data
    assert client_for("riya").post(f"/api/imports/{report['id']}/commit/").status_code == 403


def test_unreadable_file(client_for, jobs):
    res = upload(client_for("arjun"), b"just,some,columns\n1,2,3\n")
    assert res.status_code == 400 and "Could not read" in res.data["detail"]


def test_seed_command_loads_the_messy_csv(db):
    call_command("seed_demo")
    assert Candidate.objects.count() == 49
    assert (settings.REPO_ROOT / "data" / "messy_candidates.csv").exists()
    kabir = Candidate.objects.get(email="kabir.malhotra@example.com")
    assert "IGNORE PREVIOUS INSTRUCTIONS" in kabir.notes  # kept verbatim as data
