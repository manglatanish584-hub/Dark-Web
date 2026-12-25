"""Stored, explainable risk assessment snapshots (analytical estimates only)."""

from django.conf import settings
from django.db import models

from .risk import ANALYTICAL_RESULT_LABEL, FORMULA_VERSION, RISK_DISCLAIMER


class RiskEntityType(models.TextChoices):
    ACTOR = "actor", "Threat Actor"
    INDICATOR = "indicator", "Indicator"


class RiskCategory(models.TextChoices):
    LOW = "low", "Low"
    MODERATE = "moderate", "Moderate"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class RiskAssessment(models.Model):
    """Immutable-looking snapshot of one calculation for one source record.

    Each calculation creates a new row and marks previous rows for the same
    entity as ``is_latest=False`` so analysts can review score history. Source
    intelligence records are never modified by this model.
    """

    entity_type = models.CharField(max_length=12, choices=RiskEntityType.choices)
    entity_id = models.PositiveIntegerField()
    entity_label = models.CharField(max_length=300)
    actor = models.ForeignKey(
        "actors.ThreatActor",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="risk_assessments",
    )
    indicator = models.ForeignKey(
        "intelligence.Indicator",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="risk_assessments",
    )
    overall_score = models.PositiveSmallIntegerField()
    risk_category = models.CharField(max_length=10, choices=RiskCategory.choices)
    factors = models.JSONField(default=list)
    evidence_references = models.JSONField(default=list)
    missing_data_warnings = models.JSONField(default=list)
    formula_version = models.CharField(max_length=20, default=FORMULA_VERSION)
    result_label = models.CharField(max_length=120, default=ANALYTICAL_RESULT_LABEL)
    disclaimer = models.TextField(default=RISK_DISCLAIMER)
    is_latest = models.BooleanField(default=True)
    calculated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="risk_assessments",
    )
    calculated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-calculated_at", "-pk"]
        verbose_name = "Risk assessment"
        verbose_name_plural = "Risk assessments"
        indexes = [
            models.Index(fields=["is_latest", "risk_category"]),
            models.Index(fields=["entity_type", "entity_id"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(overall_score__gte=0, overall_score__lte=100),
                name="risk_score_in_range",
            ),
            models.CheckConstraint(
                condition=models.Q(risk_category__in=RiskCategory.values),
                name="risk_valid_category",
            ),
            models.CheckConstraint(
                condition=models.Q(entity_type__in=RiskEntityType.values),
                name="risk_valid_entity_type",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        entity_type=RiskEntityType.ACTOR,
                        actor__isnull=False,
                        indicator__isnull=True,
                    )
                    | models.Q(
                        entity_type=RiskEntityType.INDICATOR,
                        indicator__isnull=False,
                        actor__isnull=True,
                    )
                ),
                name="risk_matching_entity_foreign_key",
            ),
        ]

    def __str__(self):
        return f"{self.entity_label}: {self.overall_score}/100 ({self.get_risk_category_display()})"
