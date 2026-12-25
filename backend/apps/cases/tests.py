"""Tests for investigation cases, notes, evidence links, activity and access rules."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.relationships.models import Relationship

from .models import (
    CaseActivity,
    CaseActivityAction,
    CaseEvidence,
    CaseNote,
    InvestigationCase,
)

LIST_URL = "/api/cases/"
SUMMARY_URL = "/api/cases/summary/"


class CaseAPITests(TestCase):
    def setUp(self):
        self.client = APIClient(HTTP_HOST="localhost")
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="case_staff", password="test-pass-123", is_staff=True
        )
        self.analyst = User.objects.create_user(
            username="case_analyst", password="test-pass-123"
        )
        self.other = User.objects.create_user(
            username="case_other", password="test-pass-123"
        )

        self.actor = ThreatActor.objects.create(
            name="Violet Quill (Fictional)", confidence_level="low"
        )
        self.indicator = Indicator.objects.create(
            indicator_type="domain", value="violet-quill.example"
        )
        self.evidence = Evidence.objects.create(
            title="Fictional Campaign Briefing",
            source_name="Simulated Dataset (Fictional)",
            data_classification="simulated",
        )
        self.activity = Activity.objects.create(
            title="Simulated Exercise Alpha",
            activity_type="campaign",
            event_date="2026-02-12",
        )
        self.activity.actors.add(self.actor)
        self.activity.indicators.add(self.indicator)
        self.activity.evidence.add(self.evidence)
        self.relationship = Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=self.evidence,
            confidence_level="low",
        )

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def _create_case(self, user=None, payload=None):
        if user is not None:
            self._auth(user)
        body = {"title": "Fictional Investigation Alpha"}
        if payload:
            body.update(payload)
        return self.client.post(LIST_URL, body, format="json")

    def _detail(self, case):
        return f"{LIST_URL}{case.pk}/"

    def test_anonymous_access_is_rejected_everywhere(self):
        case = InvestigationCase.objects.create(
            title="Fictional Case", created_by=self.staff, assigned_to=self.analyst
        )
        endpoints = (
            LIST_URL,
            SUMMARY_URL,
            self._detail(case),
            f"{self._detail(case)}notes/",
            f"{self._detail(case)}evidence/",
            f"{self._detail(case)}activity/",
        )
        for url in endpoints:
            self.assertEqual(
                self.client.get(url).status_code,
                status.HTTP_403_FORBIDDEN,
                msg=f"Expected 403 for GET {url}",
            )
        self.assertEqual(
            self._create_case(payload={}).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.patch(self._detail(case), {"title": "X"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self._detail(case)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"{self._detail(case)}notes/", {"note": "hello"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                f"{self._detail(case)}evidence/",
                {"evidence": self.evidence.pk},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_creates_case_with_generated_id_and_activity(self):
        response = self._create_case(self.staff, {"description": "Simulated exercise."})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data
        self.assertRegex(data["case_id"], rf"^CASE-{timezone.localdate().year}-\d{{4}}$")
        self.assertEqual(data["title"], "Fictional Investigation Alpha")
        self.assertEqual(data["status"], "open")
        self.assertEqual(data["priority"], "medium")
        self.assertEqual(data["created_by"], self.staff.pk)
        self.assertIsNone(data["assigned_to"])
        self.assertEqual(data["activity_count"], 1)

        case = InvestigationCase.objects.get(pk=data["id"])
        activity = CaseActivity.objects.get(case=case)
        self.assertEqual(activity.action, CaseActivityAction.CREATED)
        self.assertEqual(activity.performed_by, self.staff)

    def test_custom_case_id_and_unique_constraint(self):
        first = self._create_case(self.staff, {"case_id": "CASE-SIM-0001"})
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["case_id"], "CASE-SIM-0001")

        duplicate = self._create_case(self.staff, {"case_id": "CASE-SIM-0001"})
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("case_id", duplicate.data)

    def test_analyst_create_defaults_assignment_to_self(self):
        response = self._create_case(self.analyst)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["created_by"], self.analyst.pk)
        self.assertEqual(response.data["assigned_to"], self.analyst.pk)
        self.assertEqual(response.data["assigned_to_username"], self.analyst.username)

    def test_analyst_cannot_assign_to_another_user(self):
        response = self._create_case(
            self.analyst, {"assigned_to": self.other.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("assigned_to", response.data)

    def test_case_updates_record_activity_history(self):
        created = self._create_case(self.staff)
        case_id = created.data["id"]
        url = f"{LIST_URL}{case_id}/"
        self._auth(self.staff)

        r1 = self.client.patch(
            url, {"status": "in_progress", "priority": "critical"}, format="json"
        )
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data["status"], "in_progress")
        self.assertEqual(r1.data["priority"], "critical")

        r2 = self.client.patch(
            url, {"assigned_to": self.analyst.pk}, format="json"
        )
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.data["assigned_to"], self.analyst.pk)

        r3 = self.client.patch(
            url, {"title": "Fictional Investigation Alpha - Revised"}, format="json"
        )
        self.assertEqual(r3.status_code, status.HTTP_200_OK)

        actions = list(
            CaseActivity.objects.filter(case_id=case_id)
            .order_by("timestamp", "pk")
            .values_list("action", flat=True)
        )
        self.assertEqual(
            actions,
            [
                CaseActivityAction.CREATED,
                CaseActivityAction.STATUS_CHANGED,
                CaseActivityAction.PRIORITY_CHANGED,
                CaseActivityAction.ASSIGNED,
                CaseActivityAction.UPDATED,
            ],
        )
        self.assertTrue(
            CaseActivity.objects.filter(
                case_id=case_id,
                action=CaseActivityAction.ASSIGNED,
                description__contains=self.analyst.username,
            ).exists()
        )

    def test_analyst_update_restrictions(self):
        created = self._create_case(self.analyst)
        url = self._detail(InvestigationCase.objects.get(pk=created.data["id"]))

        allowed = self.client.patch(
            url, {"status": "under_review", "description": "Analyst review notes."}, format="json"
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertEqual(allowed.data["status"], "under_review")

        forbidden = self.client.patch(
            url, {"assigned_to": self.other.pk}, format="json"
        )
        self.assertEqual(forbidden.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("assigned_to", forbidden.data)

    def test_delete_permissions(self):
        staff_case = InvestigationCase.objects.create(
            title="Staff Case", created_by=self.staff
        )
        analyst_case = InvestigationCase.objects.create(
            title="Analyst Case", created_by=self.analyst, assigned_to=self.analyst
        )
        assigned_case = InvestigationCase.objects.create(
            title="Assigned Case", created_by=self.staff, assigned_to=self.analyst
        )

        # Assigned analyst (not creator) cannot delete.
        self._auth(self.analyst)
        self.assertEqual(
            self.client.delete(self._detail(assigned_case)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self._detail(staff_case)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        # Creator analyst can delete their own case.
        self.assertEqual(
            self.client.delete(self._detail(analyst_case)).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(InvestigationCase.objects.filter(pk=analyst_case.pk).exists())

        # Staff can delete any remaining case.
        self._auth(self.staff)
        self.assertEqual(
            self.client.delete(self._detail(assigned_case)).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(InvestigationCase.objects.count(), 1)

    def test_invalid_input_rejected(self):
        case = InvestigationCase.objects.create(
            title="Existing Case", created_by=self.staff
        )
        self._auth(self.staff)
        invalid_payloads = (
            {},
            {"title": "   "},
            {"title": "x" * 201},
            {"priority": "urgent"},
            {"status": "archived"},
            {"case_id": "bad id!"},
            {"due_date": "not-a-date"},
            {"assigned_to": 99999},
        )
        for payload in invalid_payloads:
            response = self.client.post(LIST_URL, payload, format="json")
            self.assertEqual(
                response.status_code,
                status.HTTP_400_BAD_REQUEST,
                msg=f"Expected 400 for POST {payload}",
            )

        immutable = self.client.patch(
            self._detail(case), {"case_id": "CASE-CHANGED-1"}, format="json"
        )
        self.assertEqual(immutable.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("case_id", immutable.data)

    def test_note_creation_and_permissions(self):
        case = InvestigationCase.objects.create(
            title="Notes Case", created_by=self.staff, assigned_to=self.analyst
        )
        url = f"{self._detail(case)}notes/"

        self._auth(self.analyst)
        created = self.client.post(
            url, {"note": "  Fictional triage observation.  "}, format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["note"], "Fictional triage observation.")
        self.assertEqual(created.data["author"], self.analyst.pk)

        blank = self.client.post(url, {"note": "   "}, format="json")
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)

        listed = self.client.get(url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 1)
        self.assertTrue(
            CaseActivity.objects.filter(
                case=case, action=CaseActivityAction.NOTE_ADDED
            ).exists()
        )

        self._auth(self.other)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(url, {"note": "Intrusion"}, format="json").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_evidence_linking_reuses_existing_records_and_derives_links(self):
        evidence_count_before = Evidence.objects.count()
        case = InvestigationCase.objects.create(
            title="Evidence Case", created_by=self.staff, assigned_to=self.analyst
        )
        url = f"{self._detail(case)}evidence/"
        self._auth(self.analyst)

        created = self.client.post(
            url, {"evidence": self.evidence.pk, "notes": "Supports fictional exercise."}, format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["evidence"], self.evidence.pk)
        self.assertEqual(created.data["evidence_detail"]["title"], self.evidence.title)
        self.assertEqual(Evidence.objects.count(), evidence_count_before)
        self.assertEqual(CaseEvidence.objects.filter(case=case).count(), 1)
        self.assertTrue(
            CaseActivity.objects.filter(
                case=case, action=CaseActivityAction.EVIDENCE_ADDED
            ).exists()
        )

        duplicate = self.client.post(url, {"evidence": self.evidence.pk}, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("evidence", duplicate.data)

        missing = self.client.post(url, {"evidence": 99999}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)

        listed = self.client.get(url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 1)

        detail = self.client.get(self._detail(case))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual([a["id"] for a in detail.data["linked_actors"]], [self.actor.pk])
        self.assertEqual(
            [i["id"] for i in detail.data["linked_indicators"]], [self.indicator.pk]
        )
        self.assertEqual(len(detail.data["linked_evidence"]), 1)

        self._auth(self.other)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_evidence_unlink_keeps_underlying_evidence(self):
        case = InvestigationCase.objects.create(title="Unlink Case", created_by=self.staff)
        CaseEvidence.objects.create(case=case, evidence=self.evidence, added_by=self.staff)
        url = f"{self._detail(case)}evidence/{self.evidence.pk}/"

        self._auth(self.staff)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(CaseEvidence.objects.filter(case=case).count(), 0)
        self.assertTrue(Evidence.objects.filter(pk=self.evidence.pk).exists())
        self.assertTrue(
            CaseActivity.objects.filter(
                case=case, action=CaseActivityAction.EVIDENCE_REMOVED
            ).exists()
        )

        self._auth(self.other)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_activity_history_endpoint(self):
        created = self._create_case(
            self.staff, {"assigned_to": self.analyst.pk}
        )
        case = InvestigationCase.objects.get(pk=created.data["id"])
        detail = self._detail(case)
        url = f"{detail}activity/"

        self.assertEqual(
            self.client.post(
                f"{detail}notes/", {"note": "Review note"}, format="json"
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(
                f"{detail}evidence/", {"evidence": self.evidence.pk}, format="json"
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.patch(
                detail, {"status": "in_progress"}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        self._auth(self.analyst)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 4)
        self.assertEqual(
            [item["action"] for item in response.data["results"]],
            [
                CaseActivityAction.STATUS_CHANGED,
                CaseActivityAction.EVIDENCE_ADDED,
                CaseActivityAction.NOTE_ADDED,
                CaseActivityAction.CREATED,
            ],
        )

        self._auth(self.other)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthorized_users_cannot_access_restricted_cases(self):
        staff_case = InvestigationCase.objects.create(
            title="Staff Restricted", created_by=self.staff
        )
        analyst_case = InvestigationCase.objects.create(
            title="Analyst Own", created_by=self.analyst, assigned_to=self.analyst
        )
        assigned_case = InvestigationCase.objects.create(
            title="Assigned To Analyst", created_by=self.staff, assigned_to=self.analyst
        )
        other_case = InvestigationCase.objects.create(
            title="Other Analyst Own", created_by=self.other, assigned_to=self.other
        )

        self._auth(self.analyst)
        listed = self.client.get(LIST_URL)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 2)
        self.assertEqual(
            {item["id"] for item in listed.data["results"]},
            {analyst_case.pk, assigned_case.pk},
        )
        summary = self.client.get(SUMMARY_URL)
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data["total_cases"], 2)
        self.assertEqual(len(summary.data["recently_updated"]), 2)

        for case in (staff_case, other_case):
            self.assertEqual(
                self.client.get(self._detail(case)).status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(
                self.client.get(f"{self._detail(case)}notes/").status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(
                self.client.get(f"{self._detail(case)}evidence/").status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(
                self.client.get(f"{self._detail(case)}activity/").status_code,
                status.HTTP_404_NOT_FOUND,
            )

        self._auth(self.staff)
        self.assertEqual(self.client.get(LIST_URL).data["count"], 4)
        self.assertEqual(self.client.get(SUMMARY_URL).data["total_cases"], 4)

    def test_search_filters_and_pagination(self):
        InvestigationCase.objects.create(
            case_id="CASE-FLT-0001",
            title="Phishing Lattice",
            status="open",
            priority="critical",
            created_by=self.staff,
            assigned_to=self.analyst,
        )
        InvestigationCase.objects.create(
            case_id="CASE-FLT-0002",
            title="Credential Replay",
            status="in_progress",
            priority="high",
            created_by=self.staff,
            assigned_to=self.staff,
        )
        InvestigationCase.objects.create(
            case_id="CASE-FLT-0003",
            title="Simulated Beacon",
            status="open",
            priority="low",
            created_by=self.staff,
            assigned_to=self.analyst,
        )
        self._auth(self.staff)

        self.assertEqual(self.client.get(LIST_URL, {"status": "open"}).data["count"], 2)
        self.assertEqual(
            self.client.get(LIST_URL, {"priority": "critical"}).data["count"], 1
        )
        self.assertEqual(
            self.client.get(LIST_URL, {"assigned_to": self.analyst.pk}).data["count"], 2
        )
        self.assertEqual(
            self.client.get(LIST_URL, {"search": "Phishing"}).data["count"], 1
        )
        self.assertEqual(
            self.client.get(LIST_URL, {"search": "CASE-FLT-0002"}).data["count"], 1
        )
        paged = self.client.get(LIST_URL, {"page_size": 2, "page": 2})
        self.assertEqual(paged.data["count"], 3)
        self.assertEqual(len(paged.data["results"]), 1)
        ordered = self.client.get(LIST_URL, {"ordering": "case_id"})
        self.assertEqual(
            [item["case_id"] for item in ordered.data["results"]],
            ["CASE-FLT-0001", "CASE-FLT-0002", "CASE-FLT-0003"],
        )

    def test_assignee_choices_are_role_scoped(self):
        self.assertEqual(
            self.client.get("/api/cases/assignees/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self._auth(self.analyst)
        analyst_users = self.client.get("/api/cases/assignees/")
        self.assertEqual(analyst_users.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["username"] for item in analyst_users.data["results"]],
            [self.analyst.username],
        )
        self._auth(self.staff)
        staff_users = self.client.get("/api/cases/assignees/")
        self.assertEqual(len(staff_users.data["results"]), 3)
        for item in staff_users.data["results"]:
            self.assertEqual(set(item.keys()), {"id", "username", "is_staff"})

    def test_summary_dashboard_counts(self):
        InvestigationCase.objects.create(
            title="Open One", status="open", priority="low", created_by=self.staff
        )
        InvestigationCase.objects.create(
            title="Open Two", status="open", priority="medium", created_by=self.staff
        )
        InvestigationCase.objects.create(
            title="Progress One",
            status="in_progress",
            priority="critical",
            created_by=self.staff,
        )
        InvestigationCase.objects.create(
            title="Review One",
            status="under_review",
            priority="critical",
            created_by=self.staff,
        )

        self._auth(self.staff)
        data = self.client.get(SUMMARY_URL).data
        self.assertEqual(data["total_cases"], 4)
        self.assertEqual(data["open_cases"], 2)
        self.assertEqual(data["in_progress_cases"], 1)
        self.assertEqual(data["critical_cases"], 2)
        self.assertEqual(len(data["recently_updated"]), 4)
