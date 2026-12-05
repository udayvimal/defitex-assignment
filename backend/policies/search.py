"""BM25 keyword search over policy chunks, in plain Python."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from policies.models import PolicyChunk

K1 = 1.5
B = 0.75
MIN_SCORE = 1.5

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "could",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "me",
        "must",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "should",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "up",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "about",
        "any",
        "all",
        "also",
        "each",
        "other",
        "only",
        "per",
        "same",
        "such",
        "very",
        "within",
        "without",
    ]
)

SYNONYMS = {
    "salary": ["compensation", "fixed"],
    "pay": ["compensation", "paid"],
    "ctc": ["compensation", "salary"],
    "bonus": ["bonus", "referral"],
    "joining": ["join"],
    "start": ["join", "joining"],
    "hire": ["hired"],
    "hiring": ["hired"],
    "bgv": ["background", "verification"],
}


def _stem(word: str) -> str:
    if word.endswith(("us", "ss")):
        return word
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def _expand(query_terms: list[str]) -> list[str]:
    extra = [_stem(s) for t in query_terms for s in SYNONYMS.get(t, [])]
    return query_terms + extra


@dataclass
class Hit:
    chunk: PolicyChunk
    score: float
    matched: list[str]


def search(query: str, limit: int = 4, chunks=None) -> list[Hit]:
    chunks = list(chunks if chunks is not None else PolicyChunk.objects.select_related("document"))
    terms = _expand(tokenize(query))
    if not chunks or not terms:
        return []

    docs = [Counter(tokenize(f"{c.section} {c.text}")) for c in chunks]
    avg_len = sum(sum(d.values()) for d in docs) / len(docs)
    df = Counter(term for d in docs for term in set(d))
    n = len(docs)

    hits = []
    for chunk, tf in zip(chunks, docs, strict=False):
        length = sum(tf.values())
        score, matched = 0.0, []
        for term in set(terms):
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * tf[term] * (K1 + 1) / (tf[term] + K1 * (1 - B + B * length / avg_len))
            matched.append(term)
        if score >= MIN_SCORE:
            hits.append(Hit(chunk, round(score, 2), sorted(matched)))
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]
