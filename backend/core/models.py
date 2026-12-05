from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """A person using the tool. The role decides what they may change (see core/permissions.py)."""

    class Role(models.TextChoices):
        RECRUITER = "recruiter", "Recruiter"
        HIRING_MANAGER = "hiring_manager", "Hiring manager"
        VIEWER = "viewer", "Viewer"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)

    @property
    def display_name(self) -> str:
        return self.get_full_name() or self.username
