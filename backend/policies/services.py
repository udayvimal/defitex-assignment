from django.db import transaction

from actions.models import AuditLog
from core import permissions
from core.errors import DomainError, PermissionDenied
from policies.chunking import chunk_document, extract_text
from policies.models import PolicyChunk, PolicyDocument

ALLOWED_EXTENSIONS = (".md", ".txt", ".pdf")
MAX_BYTES = 2 * 1024 * 1024


@transaction.atomic
def ingest(*, filename: str, content: bytes, actor, title: str = "") -> PolicyDocument:
    decision = permissions.can_write_anything(actor)
    if not decision:
        raise PermissionDenied(decision.reason)
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise DomainError(f"Upload a {', '.join(ALLOWED_EXTENSIONS)} file.")
    if len(content) > MAX_BYTES:
        raise DomainError("Policy file is larger than 2 MB.")
    try:
        text = extract_text(filename, content)
    except Exception as exc:
        raise DomainError(f"Could not read the file: {exc}")
    if len(text.strip()) < 50:
        raise DomainError("The file has almost no readable text (is it a scanned PDF?).")

    title = title.strip() or _title_from(text) or filename
    doc = PolicyDocument.objects.create(title=title[:200], filename=filename[:200], text=text, uploaded_by=actor)
    chunks = chunk_document(text, title=title)
    PolicyChunk.objects.bulk_create(
        PolicyChunk(document=doc, ordinal=i, section=c["section"][:200], text=c["text"]) for i, c in enumerate(chunks)
    )
    AuditLog.objects.create(
        actor=actor,
        action=AuditLog.Action.CREATE,
        entity_type="policy",
        entity_id=doc.pk,
        entity_label=doc.title,
        after={"filename": doc.filename, "chunks": len(chunks)},
    )
    return doc


def _title_from(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip().lstrip("#").strip()[:200]
    return ""


@transaction.atomic
def delete(*, document: PolicyDocument, actor) -> None:
    decision = permissions.can_write_anything(actor)
    if not decision:
        raise PermissionDenied(decision.reason)
    AuditLog.objects.create(
        actor=actor,
        action=AuditLog.Action.DELETE,
        entity_type="policy",
        entity_id=document.pk,
        entity_label=document.title,
        before={"filename": document.filename},
    )
    document.delete()
