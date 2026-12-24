"""Tests for GET /api/intelligence/timeline/."""

import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.relationships.models import Relationship

from .models import Activity, Evidence, Indicator

URL = "/api/intelligence/timeline/"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TimelineAPITests(TestCase):
    def setUp(self):
        self.client = APIClient(HTTP_HOST="localhost")
        self.actor = ThreatActor.objects.create(name="Night Viper (Fictional)")
        self.indicator = Indicator.objects.create(
            indicator_type="domain",
            value="night-viper.example.org",
            first_seen=timezone.datetime(2026, 1, 20).date(),
            last_seen=timezone.datetime(2026, 2, 22).date(),
        )
        self.evidence = Evidence.objects.create(
            title="Fictional Report B - Phishing Drill",
            source_name="Simulated Dataset (Fictional)",
            description="Simulated phishing drill notes.",
            data_classification="simulated",
            collected_at=timezone.make_aware(
                timezone.datetime(2026, 3, 5, 12, 30, 45)
            ),
        )
        self.activity = Activity.objects.create(
            title="Simulated Phishing Drill",
            description="Simulated phishing drill campaign observation.",
            activity_type="observation",
            event_date=timezone.datetime(2026, 2, 20).date(),
        )
        self.activity.actors.add(self.actor)
        self.activity.indicators.add(self.indicator)
        self.activity.evidence.add(self.evidence)
        Relationship.objects.create(
            relationship_type="observed_in",
            actor=self.actor,
            activity=self.activity,
            evidence=self.evidence,
        )

    def test_date_normalization_ordering_and_structure(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data
        self.assertNotIn("results", data.get("query", {}))
        self.assertIn("disclaimer", data)
        self.assertIn("NOT proof of identity", data["disclaimer"])
        self.assertEqual(data["count"], len(data["results"]))

        dates = []
        for event in data["results"]:
            self.assertRegex(event["date"], ISO_DATE)
            for key in ("id", "date", "event_type", "title", "description", "related"):
                self.assertIn(key, event)
            self.assertTrue(event["requires_analyst_review"])
            dates.append(event["date"])
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(
            {event["event_type"] for event in data["results"]},
            {
                "activity",
                "indicator_first_seen",
                "indicator_last_seen",
                "evidence_collected",
            },
        )

        evidence_event = next(
            e for e in data["results"] if e["event_type"] == "evidence_collected"
        )
        self.assertEqual(evidence_event["date"], "2026-03-05")
        activity_event = next(
            e for e in data["results"] if e["event_type"] == "activity"
        )
        self.assertEqual(activity_event["date"], "2026-02-20")
        self.assertEqual(activity_event["related"]["actors"][0]["id"], self.actor.pk)
        self.assertEqual(
            activity_event["related"]["indicators"][0]["id"], self.indicator.pk
        )
        self.assertEqual(
            activity_event["related"]["evidence"][0]["id"],
            f"evidence:{self.evidence.pk}",
        )

    def test_missing_dates_handled_safely(self):
        Indicator.objects.create(
            indicator_type="ip",
            value="192.0.2.23",
            first_seen=None,
            last_seen=None,
        )
        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["meta"]["missing_dates_skipped"], 2)
        for event in response.data["results"]:
            self.assertRegex(event["date"], ISO_DATE)

    def test_empty_dataset(self):
        Relationship.objects.all().delete()
        for model in (Activity, Evidence, Indicator, ThreatActor):
            model.objects.all().delete()
        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_filters_and_invalid_query_parameters(self):
        all_events = self.client.get(URL).data["count"]
        self.assertEqual(
            self.client.get(URL, {"event_type": "activity"}).data["count"], 1
        )
        self.assertEqual(
            self.client.get(URL, {"activity_type": "observation"}).data["count"], 1
        )
        self.assertEqual(
            self.client.get(URL, {"start_date": "2026-02-20"}).data["count"], 3
        )
        self.assertEqual(
            self.client.get(
                URL, {"include_indicators": "false", "include_evidence": "false"}
            ).data["count"],
            1,
        )
        descending = self.client.get(URL, {"ordering": "-date"}).data["results"]
        self.assertEqual(
            [e["date"] for e in descending],
            sorted((e["date"] for e in descending), reverse=True),
        )
        self.assertLess(
            self.client.get(URL, {"actor": self.actor.pk}).data["count"], all_events
        )

        for params in (
            {"event_type": "bogus"},
            {"activity_type": "unknown"},
            {"start_date": "not-a-date"},
            {"ordering": "sideways"},
            {"actor": "abc"},
            {"include_indicators": "maybe"},
            {"start_date": "2026-05-01", "end_date": "2026-01-01"},
        ):
            self.assertEqual(
                self.client.get(URL, params).status_code,
                status.HTTP_400_BAD_REQUEST,
                msg=f"Expected 400 for {params}",
            )

    def test_anonymous_writes_rejected(self):
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(
                getattr(self.client, method)(URL, {}).status_code,
                status.HTTP_403_FORBIDDEN,
            )
