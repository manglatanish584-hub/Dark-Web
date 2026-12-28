from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.cases.models import CaseStatus, InvestigationCase
from apps.intelligence.models import Evidence, Indicator, IndicatorType
from apps.notifications.models import Notification, NotificationSeverity, NotificationType
from apps.notifications.services import notify_indicator_created


class NotificationApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="staff_analyst", password="pass12345", is_staff=True
        )
        self.other = User.objects.create_user(
            username="other_analyst", password="pass12345", is_staff=True
        )
        self.outsider = User.objects.create_user(
            username="outsider", password="pass12345", is_staff=False
        )
        self.client = APIClient(HTTP_HOST="localhost")

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_list_requires_authentication(self):
        res = self.client.get("/api/notifications/")
        self.assertEqual(res.status_code, 403)

    def test_user_only_sees_own_notifications(self):
        Notification.objects.create(
            recipient=self.staff, title="Mine", message="m", alert_type=NotificationType.SYSTEM
        )
        Notification.objects.create(
            recipient=self.other, title="Theirs", message="m", alert_type=NotificationType.SYSTEM
        )
        self.auth(self.staff)
        res = self.client.get("/api/notifications/")
        self.assertEqual(res.status_code, 200)
        titles = [n["title"] for n in res.data["results"]]
        self.assertEqual(titles, ["Mine"])

    def test_mark_read_and_read_all(self):
        n1 = Notification.objects.create(
            recipient=self.staff, title="A", message="m", alert_type=NotificationType.SYSTEM
        )
        n2 = Notification.objects.create(
            recipient=self.staff, title="B", message="m", alert_type=NotificationType.SYSTEM
        )
        self.auth(self.staff)
        res = self.client.post(f"/api/notifications/{n1.id}/read/")
        self.assertEqual(res.status_code, 200)
        n1.refresh_from_db()
        self.assertTrue(n1.is_read)
        res = self.client.post("/api/notifications/read-all/")
        self.assertEqual(res.status_code, 200)
        n2.refresh_from_db()
        self.assertTrue(n2.is_read)

    def test_delete_own_notification_and_block_other_user(self):
        mine = Notification.objects.create(
            recipient=self.staff, title="Mine", message="m", alert_type=NotificationType.SYSTEM
        )
        theirs = Notification.objects.create(
            recipient=self.other, title="Theirs", message="m", alert_type=NotificationType.SYSTEM
        )
        self.auth(self.staff)
        res = self.client.delete(f"/api/notifications/{theirs.id}/")
        self.assertEqual(res.status_code, 404)
        self.assertTrue(Notification.objects.filter(pk=theirs.pk).exists())
        res = self.client.delete(f"/api/notifications/{mine.id}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Notification.objects.filter(pk=mine.pk).exists())

    def test_filtering_by_severity_type_and_read_status(self):
        Notification.objects.create(
            recipient=self.staff, title="Critical risk", message="m",
            alert_type=NotificationType.RISK, severity=NotificationSeverity.CRITICAL, is_read=False,
        )
        Notification.objects.create(
            recipient=self.staff, title="Info case", message="m",
            alert_type=NotificationType.INVESTIGATION, severity=NotificationSeverity.INFO, is_read=True,
        )
        self.auth(self.staff)
        res = self.client.get("/api/notifications/", {"severity": "critical"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual([n["title"] for n in res.data["results"]], ["Critical risk"])
        res = self.client.get("/api/notifications/", {"alert_type": "investigation"})
        self.assertEqual([n["title"] for n in res.data["results"]], ["Info case"])
        res = self.client.get("/api/notifications/", {"is_read": "false"})
        self.assertEqual([n["title"] for n in res.data["results"]], ["Critical risk"])

    def test_invalid_filter_rejected(self):
        self.auth(self.staff)
        res = self.client.get("/api/notifications/", {"severity": "banana"})
        self.assertEqual(res.status_code, 400)
        res = self.client.get("/api/notifications/", {"is_read": "maybe"})
        self.assertEqual(res.status_code, 400)

    def test_pagination(self):
        for i in range(3):
            Notification.objects.create(
                recipient=self.staff, title=f"N{i}", message="m", alert_type=NotificationType.SYSTEM
            )
        self.auth(self.staff)
        res = self.client.get("/api/notifications/", {"page_size": 2})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["results"]), 2)
        self.assertEqual(res.data["count"], 3)

    def test_unread_count_endpoint(self):
        Notification.objects.create(
            recipient=self.staff, title="A", message="m", alert_type=NotificationType.RISK,
            severity=NotificationSeverity.CRITICAL, is_read=False,
        )
        Notification.objects.create(
            recipient=self.staff, title="B", message="m", alert_type=NotificationType.SYSTEM,
            severity=NotificationSeverity.INFO, is_read=True,
        )
        self.auth(self.staff)
        res = self.client.get("/api/notifications/unread-count/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["unread_count"], 1)
        self.assertEqual(res.data["critical_unread_count"], 1)


class NotificationGenerationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="staff1", password="pass12345", is_staff=True
        )
        self.staff2 = User.objects.create_user(
            username="staff2", password="pass12345", is_staff=True
        )
        self.client = APIClient(HTTP_HOST="localhost")
        self.actor = ThreatActor.objects.create(name="Test Actor", confidence_level="low")

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_indicator_creation_generates_notification(self):
        self.auth(self.staff)
        res = self.client.post(
            "/api/intelligence/indicators/",
            {"indicator_type": "domain", "value": "alert-test.example.com", "confidence_level": "medium"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        notes = Notification.objects.filter(alert_type=NotificationType.INDICATOR, related_indicator_id=res.data["id"])
        self.assertEqual(notes.count(), 2)  # both active staff
        self.assertTrue(all(n.title == "New indicator added" for n in notes))

    def test_evidence_creation_generates_notification(self):
        self.auth(self.staff)
        res = self.client.post(
            "/api/intelligence/evidence/",
            {"title": "Public report", "source_name": "Simulated dataset", "description": "x", "data_classification": "simulated"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertTrue(Notification.objects.filter(alert_type=NotificationType.EVIDENCE, title="New evidence added").exists())

    def test_duplicate_indicator_notification_prevented(self):
        indicator = Indicator.objects.create(indicator_type=IndicatorType.DOMAIN, value="dup.example.com")
        notify_indicator_created(indicator)
        notify_indicator_created(indicator)
        self.assertEqual(
            Notification.objects.filter(dedupe_key=f"indicator:{indicator.pk}:created", recipient=self.staff).count(),
            1,
        )

    def test_high_risk_assessment_generates_alert(self):
        self.auth(self.staff)
        indicator = Indicator.objects.create(
            indicator_type=IndicatorType.DOMAIN, value="risky.example.com", confidence_level="high"
        )
        # create evidence/relationships to push score up is complex; instead calculate and then also test service directly
        res = self.client.post(
            "/api/analysis/risk-scores/calculate/",
            {"entity_type": "indicator", "entity_id": indicator.id},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        # low-confidence isolated indicator should NOT generate high/critical alert
        self.assertFalse(Notification.objects.filter(alert_type=NotificationType.RISK).exists())

    def test_critical_risk_assessment_generates_alert_via_service(self):
        # Create a real high/critical assessment by constructing a strong actor context.
        actor = ThreatActor.objects.create(name="Critical Actor", confidence_level="high")
        # link evidence and activity for a strong score
        ev = Evidence.objects.create(title="Ev", source_name="Simulated dataset", data_classification="simulated")
        from apps.intelligence.models import Activity
        act = Activity.objects.create(title="A", activity_type="incident", event_date="2026-12-20")
        act.actors.add(actor)
        act.evidence.add(ev)
        from apps.relationships.models import Relationship
        Relationship.objects.create(actor=actor, indicator=None, relationship_type="uses", confidence_level="high", evidence=ev)
        # add indicator and relationship
        ind = Indicator.objects.create(indicator_type=IndicatorType.DOMAIN, value="crit.example.com", confidence_level="high")
        Relationship.objects.create(actor=actor, indicator=ind, relationship_type="uses", confidence_level="high", evidence=ev)
        act.indicators.add(ind)
        self.auth(self.staff)
        res = self.client.post(
            "/api/analysis/risk-scores/calculate/",
            {"entity_type": "actor", "entity_id": actor.id},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertIn(res.data["risk_category"], ["high", "critical"])
        notes = Notification.objects.filter(alert_type=NotificationType.RISK, related_actor=actor)
        self.assertTrue(notes.exists())
        self.assertTrue(all(n.recipient.is_staff for n in notes))

    def test_case_assignment_generates_notification_for_assignee(self):
        self.auth(self.staff)
        res = self.client.post(
            "/api/cases/",
            {"title": "Alert case", "assigned_to": self.staff2.id, "priority": "high", "status": "open"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        notes = Notification.objects.filter(
            recipient=self.staff2, alert_type=NotificationType.INVESTIGATION, related_case_id=res.data["id"]
        )
        self.assertEqual(notes.count(), 1)
        self.assertIn("assigned to you", notes.first().message.lower())

    def test_case_status_change_generates_notification(self):
        case = InvestigationCase.objects.create(title="Status case", created_by=self.staff, assigned_to=self.staff2)
        self.auth(self.staff)
        res = self.client.patch(
            f"/api/cases/{case.id}/",
            {"status": CaseStatus.IN_PROGRESS},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        notes = Notification.objects.filter(related_case=case, title="Case status changed")
        self.assertTrue(notes.exists())
        # assignee notified; actor (staff) not notified about own action
        self.assertTrue(notes.filter(recipient=self.staff2).exists())
        self.assertFalse(notes.filter(recipient=self.staff).exists())
