from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Stage(models.TextChoices):
    APPLIED = "applied", "Applied"
    SCREENING = "screening", "Screening"
    INTERVIEW = "interview", "Interview"
    OFFER = "offer", "Offer"
    HIRED = "hired", "Hired"
    REJECTED = "rejected", "Rejected"


# Allowed moves. A candidate goes forward one step at a time, can be rejected
# from any open stage, and a rejected candidate can be re-opened.
# Hired is final: undoing a hire goes through the audit log's undo, not a move.
TRANSITIONS: dict[str, set[str]] = {
    Stage.APPLIED: {Stage.SCREENING, Stage.REJECTED},
    Stage.SCREENING: {Stage.INTERVIEW, Stage.REJECTED},
    Stage.INTERVIEW: {Stage.OFFER, Stage.REJECTED},
    Stage.OFFER: {Stage.HIRED, Stage.REJECTED},
    Stage.REJECTED: {Stage.APPLIED},
    Stage.HIRED: set(),
}


class Job(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    title = models.CharField(max_length=120)
    team = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    recruiter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="recruiting_jobs"
    )
    hiring_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_jobs"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return self.title


class Candidate(models.Model):
    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=80, blank=True)
    current_company = models.CharField(max_length=120, blank=True)
    skills = models.CharField(max_length=300, blank=True, help_text="Comma separated")
    experience_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    job = models.ForeignKey(Job, on_delete=models.PROTECT, related_name="candidates")
    stage = models.CharField(max_length=12, choices=Stage.choices, default=Stage.APPLIED)
    notice_period_days = models.PositiveSmallIntegerField(null=True, blank=True)
    available_from = models.DateField(
        null=True, blank=True, help_text="Known joining date (e.g. last working day + 1). Overrides notice period."
    )
    expected_ctc_lpa = models.DecimalField(
        "Expected CTC (lakh per annum)", max_digits=6, decimal_places=2, null=True, blank=True
    )
    source = models.CharField(max_length=60, blank=True)
    notes = models.TextField(blank=True)
    # Optimistic concurrency: bumped on every write. A change based on an older
    # version is refused (HTTP 409) instead of silently overwriting newer data.
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [models.Index(fields=["stage"]), models.Index(fields=["notice_period_days"])]

    def __str__(self) -> str:
        return self.full_name

    def earliest_join_date(self, today: date | None = None) -> date | None:
        """Best estimate of when this person could start.

        A known date wins. Otherwise we assume notice starts today, which is the
        honest worst case for someone who has not resigned yet.
        """
        if self.available_from:
            return self.available_from
        if self.notice_period_days is None:
            return None
        return (today or timezone.localdate()) + timedelta(days=self.notice_period_days)


class StageEvent(models.Model):
    """One row per stage move, so the pipeline history is never lost."""

    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="stage_events")
    from_stage = models.CharField(max_length=12, choices=Stage.choices, blank=True)
    to_stage = models.CharField(max_length=12, choices=Stage.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    via = models.CharField(max_length=10, default="ui")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ImportReport(models.Model):
    """Result of loading a CSV: what was imported, fixed, merged or rejected, row by row."""

    filename = models.CharField(max_length=200)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    committed = models.BooleanField(default=False)
    summary = models.JSONField(default=dict)
    rows = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
