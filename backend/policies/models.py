from django.conf import settings
from django.db import models


class PolicyDocument(models.Model):
    """An uploaded policy (markdown, text or PDF). The assistant answers policy questions from these."""

    title = models.CharField(max_length=200)
    filename = models.CharField(max_length=200)
    text = models.TextField()
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class PolicyChunk(models.Model):
    """One citable piece of a document, usually one numbered clause such as 3.2."""

    document = models.ForeignKey(PolicyDocument, on_delete=models.CASCADE, related_name="chunks")
    ordinal = models.PositiveIntegerField()
    section = models.CharField(max_length=200, help_text="Human label, e.g. '§3.2 Notice period and joining'")
    text = models.TextField()

    class Meta:
        ordering = ["document_id", "ordinal"]

    def __str__(self) -> str:
        return self.section
