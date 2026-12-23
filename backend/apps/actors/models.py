from django.core.validators import MinLengthValidator
from django.db import models

from apps.common import ConfidenceLevel


class ThreatActor(models.Model):
    """A publicly reported or fictional threat actor profile.

    Store only public group/actor labels or fictional handles.
    Never store private personal information or identity claims.
    """

    name = models.CharField(
        max_length=150,
        unique=True,
        validators=[MinLengthValidator(2)],
        help_text="Public actor name or fictional handle (no private personal data).",
    )
    aliases = models.TextField(
        blank=True,
        help_text="Comma-separated public aliases or fictional handles only.",
    )
    description = models.TextField(blank=True)
    confidence_level = models.CharField(
        max_length=10,
        choices=ConfidenceLevel.choices,
        default=ConfidenceLevel.MEDIUM,
        help_text="Confidence in this record, not proof of real-world identity.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Threat actor"
        verbose_name_plural = "Threat actors"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence_level__in=ConfidenceLevel.values),
                name="actor_valid_confidence",
            ),
        ]

    def __str__(self):
        return self.name
