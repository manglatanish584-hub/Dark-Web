from django.core.exceptions import ValidationError
from django.db import models

from apps.common import ConfidenceLevel


class RelationshipType(models.TextChoices):
    USES = "uses", "Uses"
    OBSERVED_IN = "observed_in", "Observed in"
    ASSOCIATED_WITH = "associated_with", "Associated with (non-identity)"
    LINKED_TO = "linked_to", "Linked to (non-proof)"
    SUPPORTED_BY = "supported_by", "Supported by"


class Relationship(models.Model):
    """An observed or simulated association between intelligence entities.

    IMPORTANT: A relationship expresses correlation/association only.
    It is NEVER proof of a person's real-world identity, and must not be
    used for deanonymization or identity tracing.
    """

    RelationshipType = RelationshipType

    relationship_type = models.CharField(
        max_length=30,
        choices=RelationshipType.choices,
        help_text="Association type only; never proof of identity.",
    )
    description = models.TextField(
        blank=True,
        help_text="Explain the public/simulated basis for this association.",
    )
    confidence_level = models.CharField(
        max_length=10,
        choices=ConfidenceLevel.choices,
        default=ConfidenceLevel.MEDIUM,
    )

    # Entity links: set one or more sides to describe an association,
    # e.g. actor + indicator, actor + activity, or indicator + activity.
    actor = models.ForeignKey(
        "actors.ThreatActor",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="relationships",
    )
    indicator = models.ForeignKey(
        "intelligence.Indicator",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="relationships",
    )
    activity = models.ForeignKey(
        "intelligence.Activity",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="relationships",
    )

    # Primary supporting evidence for this association.
    evidence = models.ForeignKey(
        "intelligence.Evidence",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="relationships",
        help_text="Public or simulated evidence supporting this association.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Relationship"
        verbose_name_plural = "Relationships"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(relationship_type__in=RelationshipType.values),
                name="relationship_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(confidence_level__in=ConfidenceLevel.values),
                name="relationship_valid_confidence",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(actor__isnull=False)
                    | models.Q(indicator__isnull=False)
                    | models.Q(activity__isnull=False)
                ),
                name="relationship_requires_entity",
            ),
        ]

    def clean(self):
        super().clean()
        if not any([self.actor_id, self.indicator_id, self.activity_id]):
            raise ValidationError(
                "A relationship must link at least one actor, indicator, or activity."
            )

    def __str__(self):
        return f"{self.get_relationship_type_display()} ({self.confidence_level})"
