"""Tests for authorized report generation, listing, export and deletion."""

import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.relationships.models import Relationship

from .models import REPORT_DISCLAIMER, Report

GENERATE_URL = "/api/reports/generate/"
LIST_URL = "/api/reports/"


class ReportAPITests(TestCase):
    def setUp(self):
        # ALLOWED_HOSTS does not include "testserver" for standalone clients.
        self.client = APIClient(HTTP_HOST="localhost")
        self.staff = get_user_model().objects.create_user(
            username="staff_reports", password="test-pass-123", is_staff=True
        )
        self.analyst = get_user_model().objects.create_user(
            username="analyst_reports", password="test-pass-123"
        )
        self.other = get_user_model().objects.create_user(
            username="other_reports", password="test-pass-123"
        )

        self.actor = ThreatActor.objects.create(
            name="Crimson Fox (Fictional)", confidence_level="low"
        )
        self.indicator = Indicator.objects.create(
            indicator_type="domain", value="crimson-example.example"
        )
        self.evidence = Evidence.objects.create(
            title="Fictional Report A - Campaign Notes",
            source_name="Simulated Dataset (Fictional)",
            data_classification="simulated",
        )
        self.activity = Activity.objects.create(
            title="Simulated Campaign Alpha",
            description="[FICTIONAL SIMULATED DATA] Fictional campaign notes.",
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

    def _generate(self, payload=None, user=None, save=True):
        if user is not None:
            self.client.force_authenticate(user=user)
        body = {"save": save}
        if payload:
            body.update(payload)
        return self.client.post(GENERATE_URL, body, format="json")

    def test_anonymous_access_and_writes_rejected(self):
        report = Report.objects.create(
            title="Fictional Summary",
            created_by=self.staff,
            report_data={"disclaimer": REPORT_DISCLAIMER},
        )
        self.assertEqual(self.client.get(LIST_URL).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f"{LIST_URL}{report.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"{LIST_URL}{report.pk}/export/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(GENERATE_URL, {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"{LIST_URL}{report.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_generate_saves_full_report_with_disclaimer(self):
        response = self._generate(
            {"title": "Fictional Dossier", "description": "Simulated exercise."},
            user=self.staff,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data
        self.assertEqual(data["title"], "Fictional Dossier")
        self.assertEqual(data["created_by"], self.staff.pk)
        self.assertEqual(data["disclaimer"], REPORT_DISCLAIMER)

        payload = data["report_data"]
        self.assertEqual(payload["disclaimer"], REPORT_DISCLAIMER)
        self.assertTrue(payload["requires_analyst_review"])
        self.assertTrue(payload["all_evidence_simulated"])
        self.assertEqual(payload["data_classification"], "simulated")
        self.assertIn("NOT proof of identity", payload["disclaimer"])
        self.assertEqual(payload["summary"]["actor_count"], 1)
        self.assertEqual(payload["summary"]["indicator_count"], 1)
        self.assertEqual(payload["summary"]["activity_count"], 1)
        self.assertEqual(payload["summary"]["evidence_count"], 1)
        self.assertEqual(payload["summary"]["relationship_count"], 1)
        self.assertEqual(payload["actors"][0]["name"], self.actor.name)
        self.assertEqual(payload["indicators"][0]["value"], self.indicator.value)
        self.assertEqual(payload["activities"][0]["title"], self.activity.title)
        self.assertEqual(payload["evidence"][0]["title"], self.evidence.title)
        self.assertTrue(payload["evidence"][0]["simulated"])
        self.assertEqual(payload["relationships"][0]["id"], self.relationship.pk)
        self.assertEqual(
            payload["relationships"][0]["evidence"]["id"],
            f"evidence:{self.evidence.pk}",
        )
        self.assertIn("not proof of identity", payload["relationships"][0]["association_notice"].lower())
        self.assertEqual(
            payload["similarity_findings"]["classification"], "possible_association"
        )
        self.assertTrue(payload["similarity_findings"]["requires_analyst_review"])
        self.assertIn("NOT confirmed identities", payload["similarity_findings"]["disclaimer"])
        self.assertIn("disclaimer", payload["graph"])
        self.assertIn("disclaimer", payload["timeline"])
        self.assertEqual(Report.objects.count(), 1)

    def test_generate_preview_does_not_persist(self):
        response = self._generate(user=self.staff, save=False)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["disclaimer"], REPORT_DISCLAIMER)
        self.assertEqual(Report.objects.count(), 0)

    def test_list_detail_and_object_level_authorization(self):
        staff_report = Report.objects.create(
            title="Staff Report", created_by=self.staff, report_data={"disclaimer": REPORT_DISCLAIMER}
        )
        analyst_report = Report.objects.create(
            title="Analyst Report", created_by=self.analyst, report_data={"disclaimer": REPORT_DISCLAIMER}
        )

        self.client.force_authenticate(user=self.staff)
        listed = self.client.get(LIST_URL)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 2)
        self.assertEqual(
            self.client.get(f"{LIST_URL}{analyst_report.pk}/").status_code,
            status.HTTP_200_OK,
        )

        self.client.force_authenticate(user=self.analyst)
        own = self.client.get(LIST_URL)
        self.assertEqual(own.data["count"], 1)
        self.assertEqual(own.data["results"][0]["id"], analyst_report.pk)
        self.assertEqual(
            self.client.get(f"{LIST_URL}{staff_report.pk}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.client.get(LIST_URL).data["count"], 0)
        self.assertEqual(
            self.client.get(f"{LIST_URL}{analyst_report.pk}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_pagination_search_and_filters(self):
        for index, report_type in enumerate(("entity_summary", "activity_summary", "entity_summary")):
            Report.objects.create(
                title=f"Fictional Report {index}",
                report_type=report_type,
                data_classification="simulated",
                created_by=self.staff,
                report_data={"disclaimer": REPORT_DISCLAIMER},
            )

        self.client.force_authenticate(user=self.staff)
        self.assertEqual(
            self.client.get(LIST_URL, {"report_type": "activity_summary"}).data["count"], 1
        )
        self.assertEqual(
            self.client.get(LIST_URL, {"data_classification": "simulated"}).data["count"], 3
        )
        self.assertEqual(self.client.get(LIST_URL, {"search": "Report 2"}).data["count"], 1)
        paged = self.client.get(LIST_URL, {"page_size": 2, "page": 2})
        self.assertEqual(paged.data["count"], 3)
        self.assertEqual(len(paged.data["results"]), 1)

    def test_json_export_headers_content_and_authorization(self):
        response = self._generate(user=self.staff)
        report_id = response.data["id"]

        self.client.force_authenticate(user=self.analyst)
        forbidden = self.client.get(f"{LIST_URL}{report_id}/export/")
        self.assertEqual(forbidden.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.staff)
        exported = self.client.get(f"{LIST_URL}{report_id}/export/")
        self.assertEqual(exported.status_code, status.HTTP_200_OK)
        self.assertIn(f"attachment; filename=\"report-{report_id}.json\"", exported["Content-Disposition"])
        self.assertTrue(exported["Content-Type"].startswith("application/json"))
        body = json.loads(exported.content)
        self.assertEqual(body["id"], report_id)
        self.assertEqual(body["disclaimer"], REPORT_DISCLAIMER)
        self.assertTrue(body["requires_analyst_review"])
        self.assertEqual(
            body["report_data"]["evidence"][0]["data_classification"], "simulated"
        )

    def test_export_invalid_format(self):
        report = Report.objects.create(
            title="Fictional Report", created_by=self.staff, report_data={}
        )
        self.client.force_authenticate(user=self.staff)
        response = self.client.get(f"{LIST_URL}{report.pk}/export/", {"export_format": "pdf"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("export_format", response.data)

    def test_delete_permissions_and_object_level_rules(self):
        report = Report.objects.create(
            title="Fictional Report", created_by=self.staff, report_data={}
        )
        self.client.force_authenticate(user=self.analyst)
        self.assertEqual(
            self.client.delete(f"{LIST_URL}{report.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(Report.objects.count(), 1)

        self.client.force_authenticate(user=self.staff)
        self.assertEqual(
            self.client.delete(f"{LIST_URL}{report.pk}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(Report.objects.count(), 0)

    def test_invalid_input_rejected(self):
        for payload in (
            {"report_type": "bogus"},
            {"start_date": "2026-05-01", "end_date": "2026-01-01"},
            {"start_date": "not-a-date"},
            {"actor": 999},
            {"indicator": 999},
            {"activity": 999},
            {"evidence": 999},
            {"top_k": 99},
            {"min_score": 1.5},
            {"title": "x" * 201},
        ):
            response = self._generate(payload, user=self.staff)
            self.assertEqual(
                response.status_code,
                status.HTTP_400_BAD_REQUEST,
                msg=f"Expected 400 for {payload}",
            )

    def test_scope_only_contains_existing_related_records(self):
        other_actor = ThreatActor.objects.create(name="Azure Mantis (Fictional)")
        other_indicator = Indicator.objects.create(
            indicator_type="ip", value="198.51.100.42"
        )
        Relationship.objects.create(
            relationship_type="linked_to",
            actor=other_actor,
            indicator=other_indicator,
        )

        response = self._generate({"actor": self.actor.pk}, user=self.staff)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        payload = response.data["report_data"]
        self.assertEqual([a["id"] for a in payload["actors"]], [self.actor.pk])
        self.assertEqual([i["id"] for i in payload["indicators"]], [self.indicator.pk])
        self.assertEqual(
            [rel["id"] for rel in payload["relationships"]], [self.relationship.pk]
        )
        real_ids = set(Relationship.objects.values_list("pk", flat=True))
        self.assertTrue({rel["id"] for rel in payload["relationships"]} <= real_ids)
        self.assertEqual(payload["graph"]["meta"]["edge_count"], 1)

    def test_empty_dataset_generates_valid_report(self):
        Relationship.objects.all().delete()
        for model in (Activity, Evidence, Indicator, ThreatActor):
            model.objects.all().delete()
        response = self._generate(user=self.staff)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        payload = response.data["report_data"]
        self.assertEqual(payload["disclaimer"], REPORT_DISCLAIMER)
        self.assertEqual(payload["actors"], [])
        self.assertEqual(payload["indicators"], [])
        self.assertEqual(payload["activities"], [])
        self.assertEqual(payload["evidence"], [])
        self.assertEqual(payload["relationships"], [])
        self.assertEqual(payload["summary"]["relationship_count"], 0)

    def test_model_validation_and_ordering(self):
        with self.assertRaises(ValidationError):
            Report(title="   ", created_by=self.staff, report_data={}).full_clean()
        with self.assertRaises(ValidationError):
            Report(
                title="No disclaimer",
                disclaimer="",
                created_by=self.staff,
                report_data={},
            ).full_clean()

        first = Report.objects.create(
            title="First", created_by=self.staff, report_data={"disclaimer": REPORT_DISCLAIMER}
        )
        second = Report.objects.create(
            title="Second", created_by=self.staff, report_data={"disclaimer": REPORT_DISCLAIMER}
        )
        self.assertEqual(list(Report.objects.values_list("pk", flat=True)), [second.pk, first.pk])
