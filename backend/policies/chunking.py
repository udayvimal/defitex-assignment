"""Split a policy document into small, citable chunks.

A numbered clause ("3.2 For notice periods ...") becomes its own chunk, so the
assistant can cite "§3.2" instead of a vague "the policy says". Unnumbered
text is grouped into paragraphs of up to MAX_CHARS under its heading.
"""
from __future__ import annotations

import io
import re

MAX_CHARS = 900
CLAUSE_RE = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
NUMBERED_HEADING_RE = re.compile(r"^(\d+)\.\s+(.*)$")


def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p)
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("could not decode the file as text")


def _paragraphs(text: str) -> list[str]:
    """Blank-line separated paragraphs; also breaks before headings and numbered clauses."""
    out: list[str] = []
    current: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        starts_block = bool(HEADING_RE.match(stripped) or CLAUSE_RE.match(stripped))
        if not stripped or starts_block:
            if current:
                out.append(" ".join(current))
                current = []
        if stripped:
            current.append(stripped)
            if HEADING_RE.match(stripped):
                out.append(" ".join(current))
                current = []
    if current:
        out.append(" ".join(current))
    return out


def chunk_document(text: str, title: str = "Document") -> list[dict]:
    """Returns [{"section": "§3.2 Notice period and joining", "text": "..."}]."""
    chunks: list[dict] = []
    heading = title
    buffer: list[str] = []

    def flush():
        if buffer:
            body = " ".join(buffer)
            for i in range(0, len(body), MAX_CHARS):
                chunks.append({"section": heading, "text": body[i : i + MAX_CHARS]})
            buffer.clear()

    for para in _paragraphs(text):
        h = HEADING_RE.match(para)
        if h:
            flush()
            heading = h.group(1).strip()
            numbered = NUMBERED_HEADING_RE.match(heading)
            if numbered:
                heading = numbered.group(2)
            continue
        clause = CLAUSE_RE.match(para)
        if clause:
            flush()
            chunks.append({"section": f"§{clause.group(1)} {heading}", "text": para[clause.end():].strip()})
            continue
        if sum(len(b) for b in buffer) + len(para) > MAX_CHARS:
            flush()
        buffer.append(para)
    flush()
    return [c for c in chunks if c["text"].strip()]
