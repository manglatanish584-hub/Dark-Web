"""Tests for the explainable threat risk scoring engine and API."""

from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.relationships.models import Relationship

from .models import RiskAssessment
from .risk import (
    ANALYTICAL_RESULT_LABEL,
    FORMULA_VERSION,
    RISK_DISCLAIMER,
    compute_risk_assessment,
    get_risk_config,
    risk_category_for_score,
)

LIST_URL = "/api/analysis/risk-scores/"
SUMMARY_URL = "/api/analysis/risk-scores/summary/"
CALCULATE_URL = "/api/analysis/risk-scores/calculate/"


class RiskFormulaTests(TestCase):
    def test_factor_maximums_sum_to_100_and_categories_cover_boundaries(self):
        config = get_risk_config()
        self.assertEqual(sum(config["max_scores"].values()), 100)
        self.assertEqual(
            set(config["max_scores"]),
            {"confidence", "evidence", "relationships", "recency", "completeness"},
        )
        self.assertNotIn("similarity", config["max_scores"])
        self.assertNotIn("geography", config["max_scores"])
        self.assertNotIn("identity", config["max_scores"])

        for score, expected in [
            (0, "low"),
            (24, "low"),
            (25, "moderate"),
            (49, "moderate"),
            (50, "high"),
            (74, "high"),
            (75, "critical"),
            (100, "critical"),
            (-5, "low"),
            (150, "critical"),
        ]:
            with self.subTest(score=score):
                self.assertEqual(risk_category_for_score(score), expected)

    def test_invalid_configuration_is_rejected(self):
        with override_settings(RISK_SCORING_CONFIG={"max_scores": {"confidence": 10}}):
            with self.assertRaises(ImproperlyConfigured):
                get_risk_config()
        with override_settings(
            RISK_SCORING_CONFIG={"max_scores": {**get_risk_config()["max_scores"], "confidence": 31}}
        ):
            with self.assertRaises(ImproperlyConfigured):
                get_risk_config()

    def test_full_evidence_actor_calculation_is_explainable(self):
        actor = ThreatActor.objects.create(
            name="Cobalt Lantern (Fictional)",
            aliases="CL-Fiction",
            description="Fictional actor profile for risk scoring tests.",
            confidence_level="high",
        )
        evidence = [
            Evidence.objects.create(
                title=f"Fictional Briefing {i}",
                source_name="Simulated Dataset",
                description="Simulated descriptive notes.",
                data_classification="simulated",
            )
            for i in range(3)
        ]
        today = timezone.localdate()
        activity = Activity.objects.create(
            title="Simulated Exercise",
            activity_type="campaign",
            event_date=today,
        )
        activity.actors.add(actor)
        activity.evidence.add(*evidence)
        other_actor = ThreatActor.objects.create(name="Amber Finch (Fictional)")
        other_indicator = Indicator.objects.create(
            indicator_type="domain", value="amber-finch.example"
        )
        for idx in range(3):
            Relationship.objects.create(
                relationship_type="associated_with",
                actor=actor if idx == 0 else other_actor,
                indicator=other_indicator,
                activity=activity,
                evidence=evidence[idx],
                confidence_level="high",
            )

        result = compute_risk_assessment("actor", actor, today=today)
        self.assertEqual(result["entity_type"], "actor")
        self.assertEqual(result["entity_id"], actor.pk)
        self.assertEqual(result["entity_label"], actor.name)
        self.assertEqual(result["formula_version"], FORMULA_VERSION)
        self.assertEqual(result["factor_max_total"], 100)
        self.assertEqual(result["result_label"], ANALYTICAL_RESULT_LABEL)
        self.assertEqual(result["classification"], "analytical_estimate")
        self.assertTrue(result["requires_analyst_review"])
        self.assertEqual(result["disclaimer"], RISK_DISCLAIMER)
        self.assertEqual(result["overall_score"], 100)
        self.assertEqual(result["risk_category"], "critical")
        self.assertEqual(
            {factor["key"] for factor in result["factors"]},
            {"confidence", "evidence", "relationships", "recency", "completeness"},
        )
        for factor in result["factors"]:
            self.assertGreaterEqual(factor["score"], 0)
            self.assertLessEqual(factor["score"], factor["max_score"])
            self.assertTrue(factor["explanation"])
            self.assertTrue(factor["source"])
        self.assertEqual(len(result["evidence_references"]), 3)
        self.assertEqual(result["missing_data_warnings"], [])

    def test_missing_evidence_and_relationships_do_not_imply_high_risk(self):
        indicator = Indicator.objects.create(
            indicator_type="domain",
            value="quiet-example.invalid",
            confidence_level="low",
        )
        result = compute_risk_assessment(
            "indicator", indicator, today=date(2026, 12, 25)
        )
        by_key = {f["key"]: f for f in result["factors"]}
        self.assertEqual(by_key["evidence"]["score"], 0)
        self.assertEqual(by_key["evidence"]["max_score"], 25)
        self.assertEqual(by_key["relationships"]["score"], 0)
        self.assertEqual(by_key["relationships"]["max_score"], 20)
        self.assertEqual(by_key["recency"]["score"], 0)
        self.assertEqual(by_key["completeness"]["score"], 2)
        self.assertEqual(result["overall_score"], 12)
        self.assertEqual(result["risk_category"], "low")
        self.assertIn("No linked evidence references available for this record.", result["missing_data_warnings"])
        self.assertIn("No recorded relationships for this record.", result["missing_data_warnings"])
        self.assertIn("No dated activity or last_seen information available.", result["missing_data_warnings"])
        self.assertEqual(result["evidence_references"], [])
        self.assertIn("not evidence of high risk", by_key["evidence"]["explanation"].lower())

    def test_similarity_scores_are_never_used(self):
        actor = ThreatActor.objects.create(
            name="Quiet Actor (Fictional)", confidence_level="low"
        )
        result = compute_risk_assessment("actor", actor)
        self.assertEqual(result["overall_score"], 13)
        self.assertEqual(result["risk_category"], "low")
        self.assertNotIn("similarity", str(result["factors"]).lower())
        self.assertIn("Similarity scores", RISK_DISCLAIMER)

    def test_recency_bands_and_confidence_bounds(self):
        actor = ThreatActor.objects.create(
            name="Band Tester (Fictional)", confidence_level="medium"
        )
        today = date(2026, 12, 25)
        for days, expected_recency in [(10, 15), (60, 11), (120, 7), (300, 4), (500, 2)]:
            with self.subTest(days=days):
                Activity.objects.all().delete()
                act = Activity.objects.create(
                    title="Band Activity",
                    event_date=today.fromordinal(today.toordinal() - days),
                )
                act.actors.add(actor)
                result = compute_risk_assessment("actor", actor, today=today)
                recency = next(f for f in result["factors"] if f["key"] == "recency")
                self.assertEqual(recency["score"], expected_recency)


class RiskAPITests(TestCase):
    def setUp(self):
        self.client = APIClient(HTTP_HOST="localhost")
        User = get_user_model()
        self.analyst = User.objects.create_user(
            username="risk_analyst", password="test-pass-123"
        )
        self.staff = User.objects.create_user(
            username="risk_staff", password="test-pass-123", is_staff=True
        )
        self.evidence = Evidence.objects.create(
            title="Fictional Risk Briefing",
            source_name="Simulated Dataset",
            description="Simulated notes.",
            data_classification="simulated",
        )
        self.activity = Activity.objects.create(
            title="Simulated Risk Exercise",
            activity_type="incident",
            event_date=timezone.localdate(),
        )
        self.actor = ThreatActor.objects.create(
            name="Cobalt Lantern (Fictional)",
            description="Fictional profile description.",
            confidence_level="high",
        )
        self.indicator = Indicator.objects.create(
            indicator_type="domain",
            value="cobalt-lantern.example",
            description="Fictional domain indicator.",
            confidence_level="low",
        )
        self.activity.actors.add(self.actor)
        self.activity.indicators.add(self.indicator)
        self.activity.evidence.add(self.evidence)
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            activity=self.activity,
            evidence=self.evidence,
            confidence_level="high",
        )

    def _calculate(self, entity_type=None, entity_id=None, client=None, payload=None):
        data = payload if payload is not None else {"entity_type": entity_type, "entity_id": entity_id}
        return (client or self.client).post(CALCULATE_URL, data, format="json")

    def test_anonymous_access_is_denied(self):
        self.assertEqual(self.client.get(LIST_URL).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(SUMMARY_URL).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(f"{LIST_URL}1/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self._calculate("actor", self.actor.pk).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(RiskAssessment.objects.count(), 0)

    def test_calculation_summary_list_and_detail(self):
        self.client.force_authenticate(user=self.analyst)
        response = self._calculate("actor", self.actor.pk)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data
        self.assertEqual(data["entity_type"], "actor")
        self.assertEqual(data["entity_id"], self.actor.pk)
        self.assertEqual(data["calculated_by_username"], "risk_analyst")
        self.assertIsNotNone(data["calculated_at"])
        self.assertIn("analytical estimate", data["result_label"].lower())
        self.assertTrue(data["requires_analyst_review"])
        self.assertEqual(sum(f["max_score"] for f in data["factors"]), 100)
        self.assertEqual(len(data["evidence_references"]), 1)
        self.assertEqual(data["evidence_references"][0]["id"], self.evidence.pk)
        self.assertIn("not a confirmed", data["disclaimer"].lower())

        indicator_response = self._calculate("indicator", self.indicator.pk)
        self.assertEqual(indicator_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(indicator_response.data["entity_type"], "indicator")

        summary = self.client.get(SUMMARY_URL)
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data["total_records"], 2)
        self.assertEqual(
            summary.data["low"] + summary.data["moderate"]
            + summary.data["high"] + summary.data["critical"],
            2,
        )

        listed = self.client.get(LIST_URL, {"page_size": 1})
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 2)
        self.assertEqual(len(listed.data["results"]), 1)
        self.assertIsNotNone(listed.data["next"])

        detail = self.client.get(f"{LIST_URL}{data['id']}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["overall_score"], data["overall_score"])
        self.assertEqual(detail.data["factors"], data["factors"])

    def test_repeat_calculation_is_consistent_and_keeps_history(self):
        self.client.force_authenticate(user=self.staff)
        first = self._calculate("actor", self.actor.pk)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self._calculate("actor", self.actor.pk)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        for key in ("overall_score", "risk_category", "factors", "evidence_references", "missing_data_warnings"):
            self.assertEqual(first.data[key], second.data[key])
        self.assertEqual(RiskAssessment.objects.filter(entity_id=self.actor.pk).count(), 2)
        self.assertFalse(RiskAssessment.objects.get(pk=first.data["id"]).is_latest)
        self.assertTrue(RiskAssessment.objects.get(pk=second.data["id"]).is_latest)

        latest = self.client.get(LIST_URL)
        self.assertEqual(latest.data["count"], 1)
        history = self.client.get(
            LIST_URL, {"entity_type": "actor", "entity_id": self.actor.pk, "include_history": "true"}
        )
        self.assertEqual(history.data["count"], 2)

    def test_filtering_and_search(self):
        self.client.force_authenticate(user=self.analyst)
        self._calculate("actor", self.actor.pk)
        self._calculate("indicator", self.indicator.pk)

        by_type = self.client.get(LIST_URL, {"entity_type": "indicator"})
        self.assertEqual(by_type.data["count"], 1)
        self.assertEqual(by_type.data["results"][0]["entity_type"], "indicator")

        category = self._calculate("actor", self.actor.pk).data["risk_category"]
        by_category = self.client.get(LIST_URL, {"category": category})
        self.assertGreaterEqual(by_category.data["count"], 1)
        for row in by_category.data["results"]:
            self.assertEqual(row["risk_category"], category)

        searched = self.client.get(LIST_URL, {"search": "cobalt"})
        self.assertEqual(searched.data["count"], 2)

        ordered = self.client.get(LIST_URL, {"ordering": "overall_score"})
        scores = [row["overall_score"] for row in ordered.data["results"]]
        self.assertEqual(scores, sorted(scores))

    def test_invalid_input_returns_400(self):
        self.client.force_authenticate(user=self.analyst)
        for payload in (
            {},
            {"entity_type": "unknown", "entity_id": 1},
            {"entity_type": "actor", "entity_id": 0},
            {"entity_type": "actor", "entity_id": "abc"},
            {"entity_type": "actor", "entity_id": 999999},
            {"entity_type": "indicator", "entity_id": 999999},
        ):
            with self.subTest(payload=payload):
                self.assertEqual(self._calculate(payload=payload).status_code, status.HTTP_400_BAD_REQUEST)

        for params in (
            {"category": "extreme"},
            {"entity_type": "evidence"},
            {"entity_id": "abc"},
            {"include_history": "maybe"},
            {"ordering": "unknown_field"},
        ):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(LIST_URL, params).status_code, status.HTTP_400_BAD_REQUEST)

        self.assertEqual(self.client.get(f"{LIST_URL}999999/").status_code, status.HTTP_404_NOT_FOUND)

    def test_write_methods_other_than_calculate_are_not_allowed(self):
        self.client.force_authenticate(user=self.staff)
        for method in ("put", "patch", "delete"):
            self.assertEqual(
                getattr(self.client, method)(LIST_URL, {}).status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )

    def test_calculation_does_not_mutate_source_records(self):
        self.client.force_authenticate(user=self.analyst)
        before = (
            self.actor.confidence_level,
            self.indicator.confidence_level,
            self.evidence.data_classification,
        )
        self._calculate("actor", self.actor.pk)
        self._calculate("indicator", self.indicator.pk)
        self.actor.refresh_from_db()
        self.indicator.refresh_from_db()
        self.evidence.refresh_from_db()
        self.assertEqual(
            before,
            (self.actor.confidence_level, self.indicator.confidence_level, self.evidence.data_classification),
        )

    def test_source_record_cascade_deletes_assessments(self):
        self.client.force_authenticate(user=self.analyst)
        self._calculate("actor", self.actor.pk)
        self.assertEqual(RiskAssessment.objects.count(), 1)
        self.actor.delete()
        self.assertEqual(RiskAssessment.objects.count(), 0)
