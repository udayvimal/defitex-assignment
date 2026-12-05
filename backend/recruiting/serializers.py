import re

from django.db import models
from rest_framework import serializers

from recruiting.models import Candidate, ImportReport, Job, Stage, StageEvent

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")


class LowercaseEmailField(serializers.EmailField):
    """Lower-cases before validators run, so the uniqueness check is case-insensitive."""

    def to_internal_value(self, data):
        return super().to_internal_value(str(data).strip().lower())


class JobSerializer(serializers.ModelSerializer):
    recruiter_name = serializers.CharField(source="recruiter.display_name", read_only=True, default=None)
    hiring_manager_name = serializers.CharField(source="hiring_manager.display_name", read_only=True, default=None)
    stage_counts = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "team",
            "location",
            "description",
            "status",
            "recruiter",
            "recruiter_name",
            "hiring_manager",
            "hiring_manager_name",
            "stage_counts",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_stage_counts(self, job) -> dict:
        counts = getattr(job, "_stage_counts", None)
        if counts is None:
            counts = {}
            for stage in job.candidates.values_list("stage", flat=True):
                counts[stage] = counts.get(stage, 0) + 1
        return {s.value: counts.get(s.value, 0) for s in Stage}


class CandidateSerializer(serializers.ModelSerializer):
    job_title = serializers.CharField(source="job.title", read_only=True)
    stage_label = serializers.CharField(source="get_stage_display", read_only=True)
    earliest_join_date = serializers.SerializerMethodField()
    serializer_field_mapping = {
        **serializers.ModelSerializer.serializer_field_mapping,
        models.EmailField: LowercaseEmailField,
    }

    class Meta:
        model = Candidate
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "location",
            "current_company",
            "skills",
            "experience_years",
            "job",
            "job_title",
            "stage",
            "stage_label",
            "notice_period_days",
            "available_from",
            "earliest_join_date",
            "expected_ctc_lpa",
            "source",
            "notes",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["version", "created_at", "updated_at"]

    def get_earliest_join_date(self, candidate):
        d = candidate.earliest_join_date()
        return d.isoformat() if d else None

    def validate_full_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Name is too short.")
        return value

    def validate_phone(self, value):
        cleaned = re.sub(r"[\s\-()]", "", value or "")
        if cleaned and not PHONE_RE.match(cleaned):
            raise serializers.ValidationError("Use 10 to 15 digits, optionally starting with +.")
        return cleaned

    def validate_notice_period_days(self, value):
        if value is not None and value > 365:
            raise serializers.ValidationError("Notice period over a year is almost certainly a typo.")
        return value

    def validate_expected_ctc_lpa(self, value):
        if value is not None and not (0 < value < 1000):
            raise serializers.ValidationError("Expected CTC is in lakh per annum, between 0 and 1000.")
        return value

    def validate_experience_years(self, value):
        if value is not None and not (0 <= value <= 60):
            raise serializers.ValidationError("Experience must be between 0 and 60 years.")
        return value


class StageEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.display_name", read_only=True, default=None)

    class Meta:
        model = StageEvent
        fields = ["id", "from_stage", "to_stage", "actor_name", "via", "created_at"]


class ImportReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportReport
        fields = ["id", "filename", "committed", "summary", "rows", "created_at"]
