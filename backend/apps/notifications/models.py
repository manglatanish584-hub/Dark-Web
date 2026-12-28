from django.conf import settings
from django.db import models


class NotificationType(models.TextChoices):
    INDICATOR = "indicator", "Indicator"
    EVIDENCE = "evidence", "Evidence"
    RISK = "risk", "Risk"
    INVESTIGATION = "investigation", "Investigation"
    SYSTEM = "system", "System"


class NotificationSeverity(models.TextChoices):
    INFO = "info", "Info"
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class Notification(models.Model):
    """In-app alert for a single authenticated user.

    Notifications reference existing records; they never duplicate or store
    sensitive credentials/tokens. `dedupe_key` prevents the same event from
    creating repeated alerts for the same recipient.
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    alert_type = models.CharField(max_length=20, choices=NotificationType.choices)
    severity = models.CharField(
        max_length=10,
        choices=NotificationSeverity.choices,
        default=NotificationSeverity.INFO,
    )
    related_indicator = models.ForeignKey(
        "intelligence.Indicator",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notifications",
    )
    related_actor = models.ForeignKey(
        "actors.ThreatActor",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notifications",
    )
    related_case = models.ForeignKey(
        "cases.InvestigationCase",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notifications",
    )
    is_read = models.BooleanField(default=False)
    dedupe_key = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["recipient", "severity"]),
            models.Index(fields=["recipient", "alert_type"]),
            models.Index(fields=["dedupe_key"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"],
                condition=~models.Q(dedupe_key=""),
                name="unique_notification_recipient_dedupe_key",
            ),
            models.CheckConstraint(
                condition=models.Q(alert_type__in=NotificationType.values),
                name="notification_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(severity__in=NotificationSeverity.values),
                name="notification_valid_severity",
            ),
        ]

    def __str__(self):
        return f"{self.get_severity_display()} notification for {self.recipient_id}: {self.title}"
