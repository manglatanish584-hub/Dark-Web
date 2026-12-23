"""Shared choices for intelligence models.

Only public or fictional/simulated cybersecurity data should be stored.
Confidence levels describe confidence in an intelligence record, never proof
of a person's real-world identity.
"""

from django.db import models


class ConfidenceLevel(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"


class DataClassification(models.TextChoices):
    PUBLIC = "public", "Public"
    SIMULATED = "simulated", "Simulated"
