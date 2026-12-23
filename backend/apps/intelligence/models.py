import ipaddress
import re

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.common import ConfidenceLevel, DataClassification

DOMAIN_PATTERN = re.compile(
    r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$"
)
HEX_PATTERN = re.compile(r"^[0-9a-fA-F]+$")


class Evidence(models.Model):
    """A public report or fictional/simulated reference supporting a record.

    Only legally public sources or simulated data are allowed.
    """

    title = models.CharField(max_length=200)
    source_name = models.CharField(
        max_length=150,
        help_text="Publisher/dataset name or 'Simulated dataset'.",
    )
    source_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional URL to a public report; leave blank for simulated data.",
    )
    description = models.TextField(blank=True)
    collected_at = models.DateTimeField(default=timezone.now)
    data_classification = models.CharField(
        max_length=20,
        choices=DataClassification.choices,
        default=DataClassification.PUBLIC,
        help_text="Public legal source or fictional/simulated data only.",
    )

    class Meta:
        ordering = ["-collected_at"]
        verbose_name = "Evidence"
        verbose_name_plural = "Evidence"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(data_classification__in=DataClassification.values),
                name="evidence_valid_classification",
            ),
        ]

    def __str__(self):
        return self.title


class IndicatorType(models.TextChoices):
    DOMAIN = "domain", "Domain"
    IP = "ip", "IP Address"
    URL = "url", "URL"
    FILE_HASH = "file_hash", "File Hash"


class Indicator(models.Model):
    """A technical indicator from public or simulated intelligence."""

    IndicatorType = IndicatorType

    indicator_type = models.CharField(max_length=20, choices=IndicatorType.choices)
    value = models.CharField(
        max_length=255,
        help_text="Indicator value (normalized on validation).",
    )
    description = models.TextField(blank=True)
    confidence_level = models.CharField(
        max_length=10,
        choices=ConfidenceLevel.choices,
        default=ConfidenceLevel.MEDIUM,
    )
    first_seen = models.DateField(null=True, blank=True)
    last_seen = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Indicator"
        verbose_name_plural = "Indicators"
        constraints = [
            # Case-insensitive duplicate prevention for the same indicator type.
            models.UniqueConstraint(
                Lower("value"),
                "indicator_type",
                name="unique_indicator_type_value_ci",
            ),
            models.CheckConstraint(
                condition=models.Q(indicator_type__in=IndicatorType.values),
                name="indicator_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(confidence_level__in=ConfidenceLevel.values),
                name="indicator_valid_confidence",
            ),
        ]

    def clean(self):
        """Normalize and validate the value based on indicator_type."""
        super().clean()

        value = (self.value or "").strip()
        self.value = value

        if self.first_seen and self.last_seen and self.first_seen > self.last_seen:
            raise ValidationError(
                {"last_seen": "last_seen must be on or after first_seen."}
            )

        if self.indicator_type == self.IndicatorType.IP:
            try:
                ipaddress.ip_address(value)
            except ValueError as exc:
                raise ValidationError(
                    {"value": "Enter a valid IPv4 or IPv6 address."}
                ) from exc
        elif self.indicator_type == self.IndicatorType.DOMAIN:
            self.value = value.lower()
            if not DOMAIN_PATTERN.fullmatch(self.value):
                raise ValidationError(
                    {"value": "Enter a valid domain name (e.g. example.com)."}
                )
        elif self.indicator_type == self.IndicatorType.URL:
            self.value = value.lower()
            URLValidator(schemes=["http", "https"])(self.value)
        elif self.indicator_type == self.IndicatorType.FILE_HASH:
            self.value = value.lower()
            if (
                len(self.value) not in (32, 40, 64)
                or not HEX_PATTERN.fullmatch(self.value)
            ):
                raise ValidationError(
                    {"value": "Enter a valid MD5 (32), SHA-1 (40), or SHA-256 (64) hex hash."}
                )

    def __str__(self):
        return f"{self.get_indicator_type_display()}: {self.value}"


class ActivityType(models.TextChoices):
    CAMPAIGN = "campaign", "Campaign"
    OBSERVATION = "observation", "Observation"
    INCIDENT = "incident", "Incident"
    REPORT = "report", "Report"
    OTHER = "other", "Other"


class Activity(models.Model):
    """A public or simulated threat activity/event timeline entry."""

    ActivityType = ActivityType

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    activity_type = models.CharField(
        max_length=20,
        choices=ActivityType.choices,
        default=ActivityType.OBSERVATION,
    )
    event_date = models.DateField(help_text="Date of the reported/simulated event.")
    created_at = models.DateTimeField(auto_now_add=True)

    # An activity may involve many actors/indicators and be backed by many
    # evidence items; each of those can also appear across many activities.
    actors = models.ManyToManyField(
        "actors.ThreatActor",
        blank=True,
        related_name="activities",
    )
    indicators = models.ManyToManyField(
        Indicator,
        blank=True,
        related_name="activities",
    )
    evidence = models.ManyToManyField(
        Evidence,
        blank=True,
        related_name="activities",
    )

    class Meta:
        ordering = ["-event_date"]
        verbose_name = "Activity"
        verbose_name_plural = "Activities"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(activity_type__in=ActivityType.values),
                name="activity_valid_type",
            ),
        ]

    def clean(self):
        super().clean()
        if self.event_date and self.event_date > timezone.localdate():
            raise ValidationError({"event_date": "event_date cannot be in the future."})

    def __str__(self):
        return self.title
