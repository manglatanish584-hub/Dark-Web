"""Investigation case tracking built only on existing public/fictional records.

Cases never duplicate intelligence records: they reference the existing
Evidence rows, and linked threat actors/indicators are derived from those rows
through existing activities and relationships.
"""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

CASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,39}$")


class CasePriority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class CaseStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In Progress"
    UNDER_REVIEW = "under_review", "Under Review"
    CLOSED = "closed", "Closed"


class CaseActivityAction(models.TextChoices):
    CREATED = "created", "Created"
    UPDATED = "updated", "Updated"
    STATUS_CHANGED = "status_changed", "Status Changed"
    PRIORITY_CHANGED = "priority_changed", "Priority Changed"
    ASSIGNED = "assigned", "Assigned"
    NOTE_ADDED = "note_added", "Note Added"
    EVIDENCE_ADDED = "evidence_added", "Evidence Added"
    EVIDENCE_REMOVED = "evidence_removed", "Evidence Removed"


class InvestigationCase(models.Model):
    """An investigation case owned by its creator and assigned analyst."""

    case_id = models.CharField(max_length=40, unique=True, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    priority = models.CharField(
        max_length=10,
        choices=CasePriority.choices,
        default=CasePriority.MEDIUM,
    )
    status = models.CharField(
        max_length=20,
        choices=CaseStatus.choices,
        default=CaseStatus.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_cases",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_cases",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    due_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
        verbose_name = "Investigation case"
        verbose_name_plural = "Investigation cases"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(priority__in=CasePriority.values),
                name="case_valid_priority",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=CaseStatus.values),
                name="case_valid_status",
            ),
        ]

    @staticmethod
    def generate_case_id():
        """Allocate a unique CASE-YYYY-NNNN identifier when none is supplied."""
        year = timezone.localdate().year
        prefix = f"CASE-{year}-"
        last = (
            InvestigationCase.objects.filter(case_id__startswith=prefix)
            .order_by("-case_id")
            .values_list("case_id", flat=True)
            .first()
        )
        next_number = 1
        if last:
            suffix = last[len(prefix):]
            if suffix.isdigit():
                next_number = int(suffix) + 1
            else:
                next_number = InvestigationCase.objects.count() + 1
        candidate = f"{prefix}{next_number:04d}"
        while InvestigationCase.objects.filter(case_id=candidate).exists():
            next_number += 1
            candidate = f"{prefix}{next_number:04d}"
        return candidate

    def clean(self):
        super().clean()
        self.title = (self.title or "").strip()
        self.case_id = (self.case_id or "").strip()
        if self.case_id and not CASE_ID_PATTERN.fullmatch(self.case_id):
            raise ValidationError(
                {"case_id": "Use 3-40 letters, digits, hyphens or underscores."}
            )
        if not self.title:
            raise ValidationError({"title": "A case title is required."})

    def save(self, *args, **kwargs):
        if not self.case_id:
            self.case_id = self.generate_case_id()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.case_id} — {self.title}"


class CaseEvidence(models.Model):
    """Link an existing Evidence record to a case without duplicating it."""

    case = models.ForeignKey(
        InvestigationCase,
        on_delete=models.CASCADE,
        related_name="case_evidence",
    )
    evidence = models.ForeignKey(
        "intelligence.Evidence",
        on_delete=models.CASCADE,
        related_name="case_links",
    )
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="added_case_evidence",
    )
    added_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-added_at", "-pk"]
        verbose_name = "Case evidence link"
        verbose_name_plural = "Case evidence links"
        constraints = [
            models.UniqueConstraint(
                fields=["case", "evidence"],
                name="unique_case_evidence_link",
            ),
        ]

    def __str__(self):
        return f"{self.case.case_id} -> {self.evidence.title}"


class CaseNote(models.Model):
    """An analyst note attached to an investigation case."""

    case = models.ForeignKey(
        InvestigationCase,
        on_delete=models.CASCADE,
        related_name="notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="case_notes",
    )
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "Case note"
        verbose_name_plural = "Case notes"

    def clean(self):
        super().clean()
        self.note = (self.note or "").strip()
        if not self.note:
            raise ValidationError({"note": "Note text cannot be empty."})

    def __str__(self):
        return f"Note on {self.case.case_id}"


class CaseActivity(models.Model):
    """Audit trail of important changes to a case."""

    case = models.ForeignKey(
        InvestigationCase,
        on_delete=models.CASCADE,
        related_name="activity_log",
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="case_activities",
    )
    action = models.CharField(max_length=30, choices=CaseActivityAction.choices)
    description = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp", "-pk"]
        verbose_name = "Case activity"
        verbose_name_plural = "Case activities"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(action__in=CaseActivityAction.values),
                name="case_activity_valid_action",
            ),
        ]

    def __str__(self):
        return f"{self.case.case_id}: {self.get_action_display()}"
