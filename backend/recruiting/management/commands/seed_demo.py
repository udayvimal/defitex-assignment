"""Create demo users and jobs, then load data/messy_candidates.csv through the real cleaner.

    python manage.py seed_demo          # only seeds an empty database
    python manage.py seed_demo --reset  # wipes candidates/jobs/audit first (local use only)
"""
import os

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from actions.models import AuditLog
from core.models import User
from policies import services as policy_services
from policies.models import PolicyDocument
from recruiting import importer
from recruiting.models import Candidate, ImportReport, Job

DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "demo1234")
CSV_PATH = settings.REPO_ROOT / "data" / "messy_candidates.csv"
POLICY_PATH = settings.REPO_ROOT / "data" / "hiring_policy.md"

USERS = [
    ("riya", "Riya", "Sharma", User.Role.RECRUITER),
    ("meera", "Meera", "Krishnan", User.Role.RECRUITER),
    ("arjun", "Arjun", "Bhatia", User.Role.HIRING_MANAGER),
    ("guest", "Guest", "Viewer", User.Role.VIEWER),
]

JOBS = [
    ("Senior Backend Engineer", "Engineering", "Gurugram", "riya"),
    ("Frontend Developer", "Engineering", "Bengaluru", "riya"),
    ("Data Analyst", "Analytics", "Gurugram", "riya"),
    ("Product Designer", "Design", "Remote", "meera"),
    ("DevOps Engineer", "Platform", "Pune", "meera"),
]
CLOSED_JOBS = [("QA Engineer", "Engineering", "Noida", "meera")]


class Command(BaseCommand):
    help = "Seed demo users, jobs and candidates (from the messy CSV)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo data first.")

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        if reset:
            AuditLog.objects.all().delete()
            ImportReport.objects.all().delete()
            Candidate.objects.all().delete()
            Job.objects.all().delete()
            PolicyDocument.objects.all().delete()
        elif Candidate.objects.exists():
            self.stdout.write("Database already has candidates; nothing to do (use --reset to reseed).")
            return

        users = {}
        for username, first, last, role in USERS:
            user, created = User.objects.get_or_create(
                username=username, defaults={"first_name": first, "last_name": last, "role": role}
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[username] = user

        hiring_manager = users["arjun"]
        for jobs, status in ((JOBS, Job.Status.OPEN), (CLOSED_JOBS, Job.Status.CLOSED)):
            for title, team, location, recruiter in jobs:
                Job.objects.get_or_create(
                    title=title,
                    defaults={
                        "team": team, "location": location, "status": status,
                        "recruiter": users[recruiter], "hiring_manager": hiring_manager,
                        "description": f"{title} in the {team} team, based in {location}.",
                    },
                )

        # The hiring manager is on every job, so the import is not blocked by ownership.
        report = importer.preview(content=CSV_PATH.read_bytes(), filename=CSV_PATH.name, actor=hiring_manager)
        importer.commit(report_id=report.pk, actor=hiring_manager)
        report.refresh_from_db()
        policy = policy_services.ingest(
            filename=POLICY_PATH.name, content=POLICY_PATH.read_bytes(), actor=hiring_manager
        )
        self.stdout.write(self.style.SUCCESS(
            f"Seeded. CSV summary: {report.summary}. Policy '{policy.title}': {policy.chunks.count()} chunks."
        ))
