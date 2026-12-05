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
        PROPOSE = "propose", "Proposed by assistant"
        REJECT = "reject", "Proposal rejected"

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
    pending_action = models.ForeignKey(
        "PendingAction", null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_entries"
    )
    undo_of = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="undone_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type}#{self.entity_id} by {self.actor_id}"


class PendingAction(models.Model):
    """A change the assistant proposed. Nothing is written until a human approves it.

    State machine (see ARCHITECTURE.md):

        PROPOSED --approve--> EXECUTED --undo--> UNDONE
           |---reject-------> REJECTED
           |---record changed since proposal--> STALE
           |---not approved within TTL------> EXPIRED
           |---approver lacks permission----> FAILED
    """

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Waiting for approval"
        EXECUTED = "executed", "Approved and applied"
        REJECTED = "rejected", "Rejected"
        STALE = "stale", "Record changed, re-propose"
        EXPIRED = "expired", "Expired"
        FAILED = "failed", "Not allowed"
        UNDONE = "undone", "Undone"

    class Kind(models.TextChoices):
        MOVE_STAGE = "move_stage", "Move stage"
        UPDATE = "update", "Update fields"
        ADD_NOTE = "add_note", "Add note"

    kind = models.CharField(max_length=12, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PROPOSED)
    candidate = models.ForeignKey("recruiting.Candidate", on_delete=models.CASCADE, related_name="pending_actions")
    base_version = models.PositiveIntegerField(help_text="Candidate version the proposal was based on")
    before = models.JSONField(help_text="Current values of the fields being changed")
    changes = models.JSONField(help_text="New values, field -> value")
    reason = models.CharField(max_length=300, blank=True)
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    # Single-use secret sent to the browser only. The model never sees it, so even
    # a manipulated model cannot approve its own proposal.
    approval_token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
