"""Turn a messy recruiter spreadsheet into clean candidate rows, on purpose.

Every rule here is a decision, not a guess. When a value cannot be read with
confidence we leave it blank and say so, rather than invent something. Each
row gets a list of the fixes applied, so the import report shows exactly what
changed and why. The rules are pure functions so each one is unit-tested.

Decisions (also listed in CHOICES.md):
  * Email is the identity of a candidate. No valid email -> row rejected. We
    never "fix" an email (e.g. .con -> .com): a wrong guess sends offers to a
    stranger.
  * Duplicate emails inside one file are merged. Spreadsheets grow downwards,
    so the later row's non-empty values win.
  * Notice period with no unit: <= 6 means months, anything larger means days.
    Nobody has a 3-day notice period; plenty of people write "3" for 3 months.
  * A range ("60-90 days", "12-14 LPA") keeps the upper bound: it's the
    conservative number for both joining date and budget.
  * Dates are read day-first (Indian convention: 03/04/2026 = 3 April).
  * An unknown job title rejects the row: putting a candidate in the wrong
    pipeline is worse than asking the recruiter to fix one cell.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from dateutil import parser as date_parser

EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")


class CleanError(ValueError):
    """The value cannot be used and the row must be rejected."""


# --------------------------------------------------------------------- headers
HEADER_ALIASES = {
    "full_name": ["name", "full name", "candidate", "candidate name", "candidate_name"],
    "email": ["email", "e-mail", "email id", "email address", "mail"],
    "phone": ["phone", "mobile", "phone number", "contact", "contact no", "mobile no", "ph"],
    "job": ["job", "role", "position", "applied for", "job title", "opening"],
    "stage": ["stage", "status", "current status", "pipeline stage"],
    "notice": ["notice", "notice period", "np", "notice (days)", "joining time"],
    "lwd": ["lwd", "last working day", "last working date"],
    "expected_ctc": ["expected ctc", "ectc", "expected salary", "exp ctc", "expected"],
    "experience": ["experience", "exp", "total exp", "years of experience", "yoe"],
    "current_company": ["current company", "company", "current employer", "employer"],
    "location": ["location", "city", "current location"],
    "skills": ["skills", "key skills", "tech stack", "skillset"],
    "source": ["source", "sourced from", "channel"],
    "notes": ["notes", "comments", "remarks", "feedback"],
}
_HEADER_LOOKUP = {alias: canon for canon, aliases in HEADER_ALIASES.items() for alias in aliases}


def normalize_header(raw: str) -> str | None:
    key = re.sub(r"\s+", " ", (raw or "").replace("﻿", "").strip().lower().replace("_", " "))
    return _HEADER_LOOKUP.get(key)


# ---------------------------------------------------------------- field rules
def _blank(raw) -> bool:
    return raw is None or str(raw).strip().lower() in {"", "-", "--", "na", "n/a", "nil", "none", "?", "tbd"}


def clean_name(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        raise CleanError("missing name")
    value = " ".join(str(raw).replace('"', "").split())
    fixes = []
    if value.isupper() or value.islower():
        value = value.title()
        fixes.append("name capitalised")
    elif value != str(raw):
        fixes.append("extra spaces removed from name")
    return value, fixes


def clean_email(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        raise CleanError("missing email (email is how we tell candidates apart)")
    original = str(raw)
    value = original.strip().lower().removeprefix("mailto:").replace(" ", "")
    if not EMAIL_RE.match(value):
        raise CleanError(f"invalid email '{original.strip()}' (not guessing a correction)")
    return value, (["email lower-cased/trimmed"] if value != original else [])


def clean_phone(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        return "", []
    original = str(raw).strip()
    fixes = []
    first = re.split(r"[/,;]| or ", original)[0]
    if first != original:
        fixes.append("kept the first of several phone numbers")
    digits = re.sub(r"\D", "", first)
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 10 and digits[0] in "6789":
        value = "+91" + digits
        if original not in (digits, value):
            fixes.append(f"phone '{original}' -> {value}")
        return value, fixes
    return "", [f"phone '{original}' is not a valid Indian mobile number, left blank"]


_UNIT_DAYS = {"d": 1, "day": 1, "days": 1, "w": 7, "wk": 7, "wks": 7, "week": 7, "weeks": 7,
              "m": 30, "mo": 30, "mon": 30, "mons": 30, "month": 30, "months": 30, "mnth": 30, "mnths": 30}
_IMMEDIATE = {"immediate", "immediately", "immediate joiner", "0", "0 days", "available now", "can join immediately"}


def parse_notice(raw: str, lwd_raw: str = "", today: date | None = None) -> tuple[int | None, date | None, list[str]]:
    """Returns (notice_period_days, available_from, fixes)."""
    today = today or date.today()
    fixes: list[str] = []
    available_from = None
    if not _blank(lwd_raw):
        lwd = parse_date(lwd_raw)[0]
        if lwd:
            available_from = lwd + timedelta(days=1)
            fixes.append(f"last working day {lwd.isoformat()} -> available from {available_from.isoformat()}")
        else:
            fixes.append(f"last working day '{lwd_raw}' unreadable, ignored")
    if _blank(raw):
        return None, available_from, fixes

    text = str(raw).strip().lower()
    if text in _IMMEDIATE or text.startswith("immediate"):
        return 0, available_from, fixes + ([] if text == "0" else ["'immediate' read as 0 days"])
    if "serving" in text:
        days = (available_from - today).days if available_from else None
        if days is not None:
            return max(days, 0), available_from, fixes + ["serving notice: days counted to last working day"]
        return None, available_from, fixes + ["serving notice but no last working day given, left blank"]

    number, is_range = _pick_number(text)
    if number is None:
        return None, available_from, fixes + [f"notice period '{raw}' unreadable, left blank"]
    if is_range:
        fixes.append("notice range: kept the upper bound")
    unit = re.search(r"\d\s*(days?|d|weeks?|wks?|w|months?|mons?|mnths?|mo|m)\b", text)
    if unit:
        days = round(number * _UNIT_DAYS[unit.group(1)])
    elif number <= 6:
        days = round(number * 30)
        fixes.append(f"notice '{str(raw).strip()}' has no unit, read as {number:g} month(s)")
    else:
        days = round(number)
    if not fixes and text not in (f"{days}", f"{days} days"):
        fixes.append(f"notice '{str(raw).strip()}' -> {days} days")
    if "buyout" in text or "negotiable" in text:
        fixes.append("buyout/negotiable noted; kept the stated period")
    return min(days, 365), available_from, fixes


def _pick_number(text: str) -> tuple[float | None, bool]:
    """First number in the text, or the upper bound if it's a range like '60-90' / '12 to 14'."""
    rng = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)", text)
    if rng:
        return float(rng.group(2)), True
    single = re.search(r"\d+(?:\.\d+)?", text)
    return (float(single.group()), False) if single else (None, False)


def parse_ctc(raw: str) -> tuple[Decimal | None, list[str]]:
    """Expected CTC in lakh per annum (LPA)."""
    if _blank(raw):
        return None, []
    original = str(raw).strip()
    text = re.sub(r"₹|\binr\b|\brs\.?", "", original.lower()).replace(",", "").strip()
    number, is_range = _pick_number(text)
    if number is None:
        return None, [f"expected CTC '{original}' unreadable, left blank"]
    fixes = ["CTC range: kept the upper bound"] if is_range else []
    value = Decimal(str(number))

    if re.search(r"\b(cr|crore|crores)\b", text):
        value *= 100
    elif re.search(r"\d\s*k\b|thousand", text) and re.search(r"month|\bpm\b|p\.m|/m", text):
        value = value * 12 / 100
        fixes.append("monthly salary converted to LPA")
    elif re.search(r"lpa|lakh|lac|\d\s*l\b", text):
        pass
    elif value >= 10000:
        value = value / 100000
        fixes.append("rupees per annum converted to LPA")
    else:
        fixes.append(f"expected CTC '{original}' has no unit, read as LPA")
    value = value.quantize(Decimal("0.01"))
    if not (Decimal("0") < value < Decimal("1000")):
        return None, [f"expected CTC '{original}' out of range, left blank"]
    return value, fixes


def parse_experience(raw: str) -> tuple[Decimal | None, list[str]]:
    if _blank(raw):
        return None, []
    text = str(raw).strip().lower()
    if "fresher" in text or text in {"0", "nil"}:
        return Decimal("0"), ([] if text == "0" else ["'fresher' read as 0 years"])
    years = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(y|yr|yrs|year|years)?\b", text)
    months = re.search(r"(\d+)\s*(m|mo|mon|month|months)\b", text)
    if not years and not months:
        return None, [f"experience '{raw}' unreadable, left blank"]
    if months and (not years or years.start() == months.start()):
        value = Decimal(months.group(1)) / 12
    else:
        value = Decimal(years.group(1)) + (Decimal(months.group(1)) / 12 if months else 0)
    value = value.quantize(Decimal("0.1"))
    fixes = []
    if months:
        fixes.append(f"experience '{str(raw).strip()}' -> {value:g} years")
    elif "+" in text:
        fixes.append(f"experience '{str(raw).strip()}' read as {value:g} years (lower bound)")
    return value, fixes


def parse_date(raw: str) -> tuple[date | None, list[str]]:
    if _blank(raw):
        return None, []
    text = str(raw).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):  # ISO is unambiguous; don't let dayfirst flip it
        try:
            return date.fromisoformat(text), []
        except ValueError:
            return None, [f"date '{raw}' unreadable, left blank"]
    try:
        return date_parser.parse(text, dayfirst=True, fuzzy=False).date(), []
    except (ValueError, OverflowError):
        return None, [f"date '{raw}' unreadable, left blank"]


STAGE_SYNONYMS = {
    "applied": ["applied", "new", "sourced", "application received", "received", "fresh"],
    "screening": ["screening", "screen", "phone screen", "shortlisted", "hr round", "hr screen", "under review"],
    "interview": ["interview", "interviewing", "tech round", "technical round", "l1", "l2", "round 1",
                  "round 2", "onsite", "final round", "interview scheduled"],
    "offer": ["offer", "offered", "offer sent", "offer extended", "offer made"],
    "hired": ["hired", "joined", "offer accepted", "accepted"],
    "rejected": ["rejected", "declined", "not a fit", "not fit", "dropped", "withdrawn", "no show",
                 "on hold - rejected", "reject"],
}
_STAGE_LOOKUP = {syn: stage for stage, syns in STAGE_SYNONYMS.items() for syn in syns}


def parse_stage(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        return "applied", ["no stage given, set to Applied"]
    key = " ".join(str(raw).strip().lower().replace("_", " ").split())
    stage = _STAGE_LOOKUP.get(key)
    if stage is None:
        return "applied", [f"stage '{raw}' not recognised, set to Applied"]
    return stage, ([] if key == stage else [f"stage '{str(raw).strip()}' -> {stage.title()}"])


_TITLE_WORDS = {"sr": "senior", "snr": "senior", "jr": "junior", "eng": "engineer", "engg": "engineer",
                "dev": "developer", "mgr": "manager", "&": "and", "fe": "frontend", "be": "backend",
                "front-end": "frontend", "back-end": "backend", "full-stack": "fullstack", "full": "full"}


def normalize_title(title: str) -> str:
    words = re.sub(r"[.,()/]", " ", title.lower()).replace("full stack", "fullstack").split()
    return " ".join(_TITLE_WORDS.get(w, w) for w in words)


def match_job(raw: str, jobs_by_title: dict[str, int]) -> tuple[int, list[str]]:
    """jobs_by_title maps the real job title to its id."""
    if _blank(raw):
        raise CleanError("missing job / role")
    wanted = normalize_title(str(raw))
    for title, job_id in jobs_by_title.items():
        if normalize_title(title) == wanted:
            return job_id, ([] if title == str(raw).strip() else [f"job '{str(raw).strip()}' -> '{title}'"])
    raise CleanError(f"unknown job '{str(raw).strip()}' (no open job with that title)")


CITY_ALIASES = {
    "bengaluru": ["bangalore", "bengaluru", "blr", "banglore"],
    "Gurugram": ["gurgaon", "gurugram", "ggn"],
    "Delhi": ["delhi", "new delhi", "ncr", "delhi ncr"],
    "Mumbai": ["mumbai", "bombay"],
    "Hyderabad": ["hyderabad", "hyd"],
    "Pune": ["pune"],
    "Noida": ["noida"],
    "Chennai": ["chennai", "madras"],
    "Remote": ["remote", "wfh", "work from home"],
}
_CITY_LOOKUP = {alias: canon.title() for canon, aliases in CITY_ALIASES.items() for alias in aliases}


def clean_location(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        return "", []
    key = " ".join(str(raw).strip().lower().split())
    value = _CITY_LOOKUP.get(key, " ".join(str(raw).split()).title())
    return value, ([] if value == str(raw).strip() else [f"location '{str(raw).strip()}' -> {value}"])


SOURCE_ALIASES = {"linkedin": "LinkedIn", "linked in": "LinkedIn", "li": "LinkedIn", "referral": "Referral",
                  "ref": "Referral", "employee referral": "Referral", "naukri": "Naukri",
                  "naukri.com": "Naukri", "website": "Careers page", "careers page": "Careers page",
                  "career site": "Careers page", "agency": "Agency", "consultant": "Agency"}


def clean_source(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        return "", []
    key = " ".join(str(raw).strip().lower().split())
    value = SOURCE_ALIASES.get(key, str(raw).strip().title())
    return value, ([] if value == str(raw).strip() else [f"source '{str(raw).strip()}' -> {value}"])


def clean_skills(raw: str) -> tuple[str, list[str]]:
    if _blank(raw):
        return "", []
    parts = [p.strip() for p in re.split(r"[;,|/]", str(raw)) if p.strip()]
    seen, kept = set(), []
    for p in parts:
        if p.lower() not in seen:
            seen.add(p.lower())
            kept.append(p)
    value = ", ".join(kept)
    return value, ([f"removed {len(parts) - len(kept)} duplicate skill(s)"] if len(kept) < len(parts) else [])


# ------------------------------------------------------------------ row level
@dataclass
class RowResult:
    row: int  # spreadsheet line number (header is line 1)
    status: str  # ok | fixed | merged | rejected | skipped
    label: str = ""
    data: dict | None = None
    fixes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"row": self.row, "status": self.status, "label": self.label, "data": self.data,
                "fixes": self.fixes, "errors": self.errors}


def clean_row(raw: dict, jobs_by_title: dict[str, int], today: date | None = None) -> tuple[dict, list[str]]:
    """Clean one row. Raises CleanError if the row cannot be imported."""
    fixes: list[str] = []
    errors: list[str] = []

    def take(fn, *args):
        try:
            value, notes = fn(*args)
            fixes.extend(notes)
            return value
        except CleanError as exc:
            errors.append(str(exc))
            return None

    data = {
        "full_name": take(clean_name, raw.get("full_name")),
        "email": take(clean_email, raw.get("email")),
        "job": take(match_job, raw.get("job"), jobs_by_title),
        "phone": take(clean_phone, raw.get("phone")),
        "stage": take(parse_stage, raw.get("stage")),
        "location": take(clean_location, raw.get("location")),
        "current_company": " ".join(str(raw.get("current_company") or "").split()),
        "skills": take(clean_skills, raw.get("skills")),
        "source": take(clean_source, raw.get("source")),
        "notes": str(raw.get("notes") or "").strip(),
    }
    try:
        notice, available_from, notes = parse_notice(raw.get("notice"), raw.get("lwd"), today)
        fixes.extend(notes)
    except CleanError as exc:  # pragma: no cover - parse_notice never raises today
        errors.append(str(exc))
        notice, available_from = None, None
    ctc = take(parse_ctc, raw.get("expected_ctc"))
    exp = take(parse_experience, raw.get("experience"))
    data.update({
        "notice_period_days": notice,
        "available_from": available_from.isoformat() if available_from else None,
        "expected_ctc_lpa": str(ctc) if ctc is not None else None,
        "experience_years": str(exp) if exp is not None else None,
    })
    if errors:
        raise CleanError("; ".join(errors))
    return data, fixes


def read_csv(content: bytes | str) -> list[dict]:
    """Decode, sniff the delimiter and map messy headers to canonical names."""
    if isinstance(content, bytes):
        for encoding in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
    else:
        text = content.lstrip("﻿")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    rows = list(reader)
    if not rows:
        raise CleanError("the file is empty")
    header = [normalize_header(h) for h in rows[0]]
    if "email" not in header or "full_name" not in header:
        raise CleanError("could not find 'name' and 'email' columns in the header row")
    out = []
    for line_no, values in enumerate(rows[1:], start=2):
        record = {"_row": line_no}
        for key, value in zip(header, values):
            if key and not (record.get(key) or "").strip():
                record[key] = value
        out.append(record)
    return out


def clean_csv(content: bytes | str, jobs_by_title: dict[str, int], today: date | None = None) -> list[RowResult]:
    results: list[RowResult] = []
    by_email: dict[str, RowResult] = {}
    for raw in read_csv(content):
        line = raw.pop("_row")
        if all(_blank(v) for v in raw.values()):
            results.append(RowResult(line, "skipped", fixes=["blank row"]))
            continue
        label = " ".join(str(raw.get("full_name") or raw.get("email") or f"row {line}").split())
        try:
            data, fixes = clean_row(raw, jobs_by_title, today)
        except CleanError as exc:
            results.append(RowResult(line, "rejected", label=label, errors=str(exc).split("; ")))
            continue

        earlier = by_email.get(data["email"])
        if earlier is not None:
            changed = [k for k, v in data.items() if v not in (None, "") and earlier.data.get(k) != v]
            for k in changed:
                earlier.data[k] = data[k]
            earlier.status = "merged"
            earlier.fixes.append(
                f"merged duplicate from line {line}"
                + (f"; later values kept for: {', '.join(changed)}" if changed else "")
            )
            results.append(RowResult(line, "skipped", label=label,
                                     fixes=[f"duplicate of line {earlier.row} (same email), merged into it"]))
            continue

        result = RowResult(line, "fixed" if fixes else "ok", label=data["full_name"], data=data, fixes=fixes)
        by_email[data["email"]] = result
        results.append(result)
    return results


def summarize(results: list[RowResult]) -> dict:
    summary = {"total_rows": len(results), "ok": 0, "fixed": 0, "merged": 0, "rejected": 0, "skipped": 0}
    for r in results:
        summary[r.status] = summary.get(r.status, 0) + 1
    summary["importable"] = summary["ok"] + summary["fixed"] + summary["merged"]
    return summary
