from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Append-only record of every change: who, when, through what, before and after."""

    class Action(models.TextChoices):
        CREATE = "create", "Created"
        UPDATE = "update", "Updated"
        DELETE = "delete", "Deleted"
        IMPORT = "import", "Imported CSV"
        UNDO = "undo", "Undo"

    class Via(models.TextChoices):
        UI = "ui", "App"
        AGENT = "agent", "Assistant (approved)"
        IMPORT = "import", "CSV import"
        SYSTEM = "system", "System"

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=10, choices=Action.choices)
    via = models.CharField(max_length=10, choices=Via.choices, default=Via.UI)
    entity_type = models.CharField(max_length=20)
    entity_id = models.PositiveIntegerField(null=True)
    entity_label = models.CharField(max_length=160, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    undo_of = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="undone_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type}#{self.entity_id} by {self.actor_id}"
