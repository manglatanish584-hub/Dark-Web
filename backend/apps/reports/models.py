"""Persisted intelligence reports built only from existing public/fictional records."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.common import DataClassification

REPORT_DISCLAIMER = (
    "This report summarizes existing public or fictional/simulated records only. "
    "Similarity scores and graph connections indicate possible associations "
    "requiring analyst review; they are NOT proof of identity, attribution, or "
    "any real-world link. No private data or deanonymization is used."
)


class ReportType(models.TextChoices):
    ENTITY_SUMMARY = "entity_summary", "Entity Summary"
    ACTIVITY_SUMMARY = "activity_summary", "Activity Summary"
    FULL_SNAPSHOT = "full_snapshot", "Full Snapshot"


class Report(models.Model):
    """A saved snapshot of an authorized, non-attribution intelligence summary."""

    title = models.CharField(max_length=200)
    report_type = models.CharField(
        max_length=30,
        choices=ReportType.choices,
        default=ReportType.ENTITY_SUMMARY,
    )
    description = models.TextField(blank=True)
    report_data = models.JSONField(default=dict)
    disclaimer = models.TextField(default=REPORT_DISCLAIMER)
    data_classification = models.CharField(
        max_length=20,
        choices=DataClassification.choices,
        default=DataClassification.SIMULATED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="generated_reports",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "Intelligence report"
        verbose_name_plural = "Intelligence reports"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(report_type__in=ReportType.values),
                name="report_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(data_classification__in=DataClassification.values),
                name="report_valid_classification",
            ),
        ]

    def clean(self):
        super().clean()
        self.title = (self.title or "").strip()
        if not self.title:
            raise ValidationError({"title": "A report title is required."})
        if not isinstance(self.report_data, dict):
            raise ValidationError({"report_data": "report_data must be a JSON object."})
        if not (self.disclaimer or "").strip():
            raise ValidationError({"disclaimer": "A disclaimer is required on every report."})

    def __str__(self):
        return self.title
