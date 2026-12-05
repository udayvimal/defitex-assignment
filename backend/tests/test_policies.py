from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

from policies import search
from policies.chunking import chunk_document
from policies.models import PolicyChunk

POLICY = (settings.REPO_ROOT / "data" / "hiring_policy.md").read_bytes()


def upload(client, name="hiring_policy.md", content=POLICY):
    return client.post("/api/policies/", {"file": SimpleUploadedFile(name, content)}, format="multipart")


def test_numbered_clauses_become_citable_chunks():
    chunks = chunk_document(POLICY.decode(), title="Policy")
    sections = [c["section"] for c in chunks]
    assert "§3.2 Notice period and joining" in sections
    clause = next(c for c in chunks if c["section"].startswith("§3.2"))
    assert clause["text"].startswith("For notice periods longer than 60 days")


def test_unnumbered_text_is_grouped_under_its_heading():
    chunks = chunk_document("# Leave\n\nPara one.\n\nPara two.\n\n# Travel\n\nPara three.", title="T")
    assert [c["section"] for c in chunks] == ["Leave", "Travel"]
    assert chunks[0]["text"] == "Para one. Para two."


def test_upload_and_search(client_for, users):
    res = upload(client_for("riya"))
    assert res.status_code == 201 and len(res.data["chunks"]) > 20
    hits = client_for("guest").get("/api/policies/search/", {"q": "notice buyout"}).data
    assert hits[0]["section"].startswith("§3.2")
    assert "buyout" in hits[0]["matched"]


def test_questions_the_policy_does_not_cover_return_nothing(client_for, users):
    upload(client_for("riya"))
    for q in ["relocation allowance", "what is the dress code", "parking"]:
        assert search.search(q) == [], q


def test_ranking_picks_the_specific_clause(client_for, users):
    upload(client_for("riya"))
    assert search.search("who can join soon")[0].chunk.section.startswith("§3.1")
    assert search.search("who approves an offer above the band")[0].chunk.section.startswith("§4.2")
    assert search.search("referral bonus")[0].matched == ["bonus", "referral"]


def test_viewer_cannot_upload(client_for, users):
    assert upload(client_for("guest")).status_code == 403


def test_wrong_file_type_and_empty_file(client_for, users):
    assert upload(client_for("riya"), name="policy.exe").status_code == 400
    assert upload(client_for("riya"), name="empty.md", content=b"# hi").status_code == 400


def test_deleting_a_document_removes_its_chunks(client_for, users):
    doc = upload(client_for("riya")).data
    assert client_for("riya").delete(f"/api/policies/{doc['id']}/").status_code == 204
    assert PolicyChunk.objects.count() == 0
