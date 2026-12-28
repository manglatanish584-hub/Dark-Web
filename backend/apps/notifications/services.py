"""Notification creation helpers.

Keep alert generation explicit (called from meaningful view actions) so we do
not create noise for minor database operations. Deduplication is enforced by a
unique (recipient, dedupe_key) constraint when a dedupe key is provided.
"""

from django.contrib.auth import get_user_model
from django.db import IntegrityError

from .models import Notification, NotificationSeverity, NotificationType


def _active_users(exclude_user=None, staff_only=False):
    User = get_user_model()
    qs = User.objects.filter(is_active=True)
    if staff_only:
        qs = qs.filter(is_staff=True)
    if exclude_user and getattr(exclude_user, "pk", None):
        qs = qs.exclude(pk=exclude_user.pk)
    return qs


def notify_users(
    recipients,
    *,
    title,
    message,
    alert_type,
    severity=NotificationSeverity.INFO,
    related_indicator=None,
    related_actor=None,
    related_case=None,
    dedupe_key="",
):
    """Create one notification per recipient, skipping duplicates safely."""
    created = []
    for recipient in recipients:
        if not getattr(recipient, "pk", None):
            continue
        lookup = {"recipient": recipient, "dedupe_key": dedupe_key} if dedupe_key else None
        defaults = {
            "title": title[:200],
            "message": message,
            "alert_type": alert_type,
            "severity": severity,
            "related_indicator": related_indicator,
            "related_actor": related_actor,
            "related_case": related_case,
            "is_read": False,
        }
        try:
            if lookup:
                obj, was_created = Notification.objects.get_or_create(
                    defaults=defaults, **lookup
                )
            else:
                obj = Notification.objects.create(recipient=recipient, dedupe_key="", **defaults)
                was_created = True
        except IntegrityError:
            was_created = False
            obj = None
        if was_created and obj is not None:
            created.append(obj)
    return created


def notify_indicator_created(indicator, *, actor=None):
    recipients = _active_users(staff_only=True)
    label = str(indicator)
    actor_name = getattr(actor, "name", None) or "an intelligence record"
    return notify_users(
        recipients,
        title="New indicator added",
        message=f"A new indicator was added: {label}. Review it in context of {actor_name}.",
        alert_type=NotificationType.INDICATOR,
        severity=NotificationSeverity.INFO,
        related_indicator=indicator,
        related_actor=actor,
        dedupe_key=f"indicator:{indicator.pk}:created",
    )


def notify_evidence_created(evidence, *, actor=None):
    recipients = _active_users(staff_only=True)
    return notify_users(
        recipients,
        title="New evidence added",
        message=f"New evidence was recorded: {evidence.title}. Source: {evidence.source_name}.",
        alert_type=NotificationType.EVIDENCE,
        severity=NotificationSeverity.INFO,
        related_actor=actor,
        dedupe_key=f"evidence:{evidence.pk}:created",
    )


def notify_risk_assessment(assessment):
    """Alert only for meaningful high/critical risk outcomes."""
    if assessment.risk_category not in ("high", "critical"):
        return []
    severity = (
        NotificationSeverity.CRITICAL
        if assessment.risk_category == "critical"
        else NotificationSeverity.HIGH
    )
    # Notify active staff (includes the calculating analyst when staff).
    recipients = _active_users(staff_only=True)
    # Ensure the calculating user is notified even if not staff.
    calc = assessment.calculated_by
    recipient_ids = {u.pk for u in recipients}
    extra = []
    if calc and calc.is_active and calc.pk not in recipient_ids:
        extra = [calc]
    recipients = list(recipients) + extra
    actor = assessment.actor if assessment.entity_type == "actor" else None
    indicator = assessment.indicator if assessment.entity_type == "indicator" else None
    return notify_users(
        recipients,
        title=f"{assessment.get_risk_category_display()} risk assessment",
        message=(
            f"{assessment.entity_label} was assessed as {assessment.get_risk_category_display()} "
            f"risk (score {assessment.overall_score}/100). This is an analytical estimate, not a confirmed threat."
        ),
        alert_type=NotificationType.RISK,
        severity=severity,
        related_actor=actor,
        related_indicator=indicator,
        dedupe_key=f"risk:{assessment.pk}:calculated",
    )


def notify_case_assigned(case, *, actor=None):
    if not case.assigned_to_id:
        return []
    assignee = case.assigned_to
    if not assignee.is_active:
        return []
    assigned_by = getattr(actor, "username", None) or "a staff member"
    return notify_users(
        [assignee],
        title="Investigation case assigned",
        message=f"Case {case.case_id} ('{case.title}') was assigned to you by {assigned_by}.",
        alert_type=NotificationType.INVESTIGATION,
        severity=NotificationSeverity.MEDIUM,
        related_case=case,
        dedupe_key=f"case:{case.pk}:assigned:{case.assigned_to_id}:{case.updated_at.isoformat()}",
    )


def notify_case_status_changed(case, *, previous_status, actor=None):
    recipients = []
    seen = set()
    for user in (case.assigned_to, case.created_by):
        if user and user.is_active and user.pk not in seen:
            # Don't notify the person who made the change about their own action.
            if actor and user.pk == actor.pk:
                continue
            seen.add(user.pk)
            recipients.append(user)
    if not recipients:
        return []
    changed_by = getattr(actor, "username", None) or "a team member"
    return notify_users(
        recipients,
        title="Case status changed",
        message=(
            f"Case {case.case_id} ('{case.title}') status changed from {previous_status} "
            f"to {case.status} by {changed_by}."
        ),
        alert_type=NotificationType.INVESTIGATION,
        severity=NotificationSeverity.INFO,
        related_case=case,
        dedupe_key=f"case:{case.pk}:status:{previous_status}:{case.status}:{case.updated_at.isoformat()}",
    )


def notify_case_important_update(case, *, summary, actor=None, severity=NotificationSeverity.INFO):
    """Notify assignee/creator about an important case update (not minor edits)."""
    recipients = []
    seen = set()
    for user in (case.assigned_to, case.created_by):
        if user and user.is_active and user.pk not in seen:
            if actor and user.pk == actor.pk:
                continue
            seen.add(user.pk)
            recipients.append(user)
    if not recipients:
        return []
    by = getattr(actor, "username", None) or "a team member"
    return notify_users(
        recipients,
        title="Case updated",
        message=f"Case {case.case_id} ('{case.title}'): {summary} (by {by}).",
        alert_type=NotificationType.INVESTIGATION,
        severity=severity,
        related_case=case,
        dedupe_key=f"case:{case.pk}:update:{summary}:{case.updated_at.isoformat()}",
    )
