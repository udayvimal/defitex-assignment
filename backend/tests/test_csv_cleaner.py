"""Each cleaning rule is a deliberate decision; these tests pin those decisions down."""

from datetime import date
from decimal import Decimal

import pytest

from recruiting import csv_cleaner as cc

TODAY = date(2026, 12, 5)
JOBS = {"Senior Backend Engineer": 1, "Frontend Developer": 2}


@pytest.mark.parametrize(
    "raw, days",
    [
        ("30 days", 30),
        ("15d", 15),
        ("2 weeks", 14),
        ("1 month", 30),
        ("3 Months", 90),
        ("1.5 months", 45),
        ("Immediate", 0),
        ("immediate joiner", 0),
        ("0", 0),
        ("3", 90),
        ("45", 45),
        ("60-90 days", 90),
        ("30 days (buyout possible)", 30),
    ],
)
def test_notice_period_rules(raw, days):
    assert cc.parse_notice(raw, today=TODAY)[0] == days


@pytest.mark.parametrize("raw", ["", "N/A", "-", "negotiable"])
def test_unreadable_notice_is_left_blank_not_guessed(raw):
    assert cc.parse_notice(raw, today=TODAY)[0] is None


def test_serving_notice_uses_last_working_day():
    days, available_from, fixes = cc.parse_notice("serving notice", "15/12/2026", today=TODAY)
    assert available_from == date(2026, 12, 16)
    assert days == 11
    assert any("last working day" in f for f in fixes)


def test_serving_notice_without_date_is_blank():
    assert cc.parse_notice("serving notice", "", today=TODAY)[:2] == (None, None)


@pytest.mark.parametrize(
    "raw, lpa",
    [
        ("28 LPA", "28"),
        ("12 L", "12"),
        ("12.5 lakh", "12.5"),
        ("24,00,000", "24"),
        ("1200000", "12"),
        ("18-20 LPA", "20"),
        ("1.2 Cr", "120"),
        ("85k per month", "10.2"),
        ("₹ 9.5 LPA", "9.5"),
    ],
)
def test_ctc_is_normalised_to_lpa(raw, lpa):
    assert cc.parse_ctc(raw)[0] == Decimal(lpa)


def test_ctc_without_unit_is_flagged():
    value, fixes = cc.parse_ctc("18")
    assert value == Decimal("18") and "no unit" in fixes[0]


@pytest.mark.parametrize(
    "raw, years",
    [
        ("6 yrs", "6"),
        ("4.5 years", "4.5"),
        ("10+", "10"),
        ("Fresher", "0"),
        ("2 yrs 6 months", "2.5"),
        ("18 months", "1.5"),
    ],
)
def test_experience_rules(raw, years):
    assert cc.parse_experience(raw)[0] == Decimal(years)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("9876543210", "+919876543210"),
        ("+91 98450 12345", "+919845012345"),
        ("098100-22334", "+919810022334"),
        ("(+91) 99001 23456", "+919900123456"),
        ("9431012345 / 9431098765", "+919431012345"),
        ("12345", ""),
    ],
)
def test_phone_normalisation(raw, expected):
    assert cc.clean_phone(raw)[0] == expected


@pytest.mark.parametrize("raw", ["vikram@example", "amit at example.com", ""])
def test_bad_email_rejects_row(raw):
    with pytest.raises(cc.CleanError):
        cc.clean_email(raw)


def test_email_is_trimmed_and_lowercased():
    assert cc.clean_email("  Priya.Nair@Example.com ")[0] == "priya.nair@example.com"


@pytest.mark.parametrize(
    "raw, stage",
    [
        ("shortlisted", "screening"),
        ("L2", "interview"),
        ("Offer Sent", "offer"),
        ("Joined", "hired"),
        ("withdrawn", "rejected"),
        ("", "applied"),
        ("On hold", "applied"),
    ],
)
def test_stage_synonyms(raw, stage):
    assert cc.parse_stage(raw)[0] == stage


@pytest.mark.parametrize("raw", ["Sr. Backend Engg", "senior backend engineer", "Sr Backend Eng"])
def test_job_title_variants_match(raw):
    assert cc.match_job(raw, JOBS)[0] == 1


def test_unknown_job_rejects_row():
    with pytest.raises(cc.CleanError, match="unknown job"):
        cc.match_job("Data Engineer", JOBS)


def test_iso_dates_are_not_flipped_by_dayfirst():
    assert cc.parse_date("2026-03-04")[0] == date(2026, 3, 4)
    assert cc.parse_date("03/04/2026")[0] == date(2026, 4, 3)


def test_headers_are_mapped_from_messy_names():
    assert cc.normalize_header("﻿Candidate Name") == "full_name"
    assert cc.normalize_header("Email ID") == "email"
    assert cc.normalize_header("NP") == "notice"
    assert cc.normalize_header("Favourite colour") is None


CSV = """Name,Email,Role,Status,Notice Period,Expected CTC
Aarav Sharma,aarav@example.com,Senior Backend Engineer,Interview,30 days,28 LPA
,,,,,
Bad Email,bad@,Frontend Developer,Applied,30 days,10 LPA
AARAV SHARMA,AARAV@example.com,Sr Backend Engineer,Offer,,30 LPA
Zoya Khan,zoya@example.com,Data Engineer,Applied,2,15 LPA
"""


def test_whole_file_merge_reject_and_skip():
    results = {r.row: r for r in cc.clean_csv(CSV, JOBS, today=TODAY)}
    assert results[2].status == "merged"
    assert results[2].data["stage"] == "offer"
    assert results[2].data["expected_ctc_lpa"] == "30.00"
    assert results[2].data["notice_period_days"] == 30
    assert results[3].status == "skipped"
    assert results[4].status == "rejected"
    assert results[5].status == "skipped"
    assert results[6].status == "rejected" and "unknown job" in results[6].errors[0]
    assert cc.summarize(list(results.values()))["importable"] == 1


def test_semicolon_delimited_file_is_sniffed():
    text = "Name;Email;Role\nTara Sen;tara@example.com;Frontend Developer\n"
    [row] = cc.clean_csv(text, JOBS, today=TODAY)
    assert row.status != "rejected"
    assert row.data["full_name"] == "Tara Sen" and row.data["job"] == 2


def test_file_without_email_column_is_refused():
    with pytest.raises(cc.CleanError, match="email"):
        cc.clean_csv("Name,Role\nA,B\n", JOBS)
