"""Tests for GET /api/relationships/graph/."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator

from .models import Relationship

URL = "/api/relationships/graph/"


class GraphAPITests(TestCase):
    def setUp(self):
        # ALLOWED_HOSTS does not include "testserver" outside Django's test
        # runner setup for standalone clients; be explicit as required.
        self.client = APIClient(HTTP_HOST="localhost")
        self.actor = ThreatActor.objects.create(
            name="Crimson Fox (Fictional)", confidence_level="low"
        )
        self.indicator = Indicator.objects.create(
            indicator_type="domain", value="crimson-example.example"
        )
        self.activity = Activity.objects.create(
            title="Simulated Campaign Alpha",
            activity_type="campaign",
            event_date="2026-02-12",
        )
        self.evidence = Evidence.objects.create(
            title="Fictional Report A",
            source_name="Simulated Dataset (Fictional)",
            data_classification="simulated",
        )

    def test_node_and_edge_structure_and_non_proof_labelling(self):
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=self.evidence,
            confidence_level="low",
        )

        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data
        self.assertNotIn("results", data)
        self.assertNotIn("count", data)
        self.assertIn("disclaimer", data)
        self.assertIn("NOT proof of identity", data["disclaimer"])

        self.assertEqual(
            {node["type"] for node in data["nodes"]},
            {"actor", "indicator", "activity", "evidence"},
        )
        for node in data["nodes"]:
            for key in ("id", "type", "label"):
                self.assertIn(key, node)
                self.assertTrue(node[key])

        self.assertEqual(len(data["edges"]), 1)
        edge = data["edges"][0]
        for key in ("id", "source", "target", "relationship_type",
                    "confidence_level", "evidence", "association_notice"):
            self.assertIn(key, edge)
        self.assertEqual(edge["relationship_type"], "uses")
        self.assertEqual(edge["confidence_level"], "low")
        self.assertEqual(edge["evidence"]["id"], f"evidence:{self.evidence.pk}")
        self.assertIn("not proof of identity", edge["association_notice"].lower())

    def test_valid_endpoints_and_no_duplicate_edges(self):
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=self.evidence,
        )
        # A second identical association must not produce a duplicate edge.
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=None,
        )

        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        node_ids = {node["id"] for node in response.data["nodes"]}
        edges = response.data["edges"]
        self.assertEqual(len(edges), 1)
        self.assertEqual(response.data["meta"]["duplicate_edges_skipped"], 1)
        for edge in edges:
            self.assertIn(edge["source"], node_ids)
            self.assertIn(edge["target"], node_ids)
        keys = [
            (e["source"], e["target"], e["relationship_type"]) for e in edges
        ]
        self.assertEqual(len(keys), len(set(keys)))

    def test_missing_evidence_and_single_entity_handled(self):
        Relationship.objects.create(
            relationship_type="linked_to",
            actor=self.actor,
            indicator=self.indicator,
            evidence=None,
        )
        # Only one entity and no evidence: cannot build a real edge.
        Relationship.objects.create(
            relationship_type="observed_in",
            activity=self.activity,
            evidence=None,
        )

        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["edges"]), 1)
        self.assertIsNone(response.data["edges"][0]["evidence"])
        self.assertIsNone(response.data["edges"][0]["evidence_id"])
        self.assertEqual(
            response.data["meta"]["skipped_edges_without_endpoints"], 1
        )

    def test_filters_and_invalid_query_parameters(self):
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=self.evidence,
            confidence_level="low",
        )
        Relationship.objects.create(
            relationship_type="observed_in",
            actor=self.actor,
            activity=self.activity,
            evidence=self.evidence,
            confidence_level="medium",
        )

        self.assertEqual(
            self.client.get(URL, {"relationship_type": "uses"}).data["meta"]["edge_count"],
            1,
        )
        self.assertEqual(
            self.client.get(URL, {"confidence_level": "medium"}).data["meta"]["edge_count"],
            1,
        )
        self.assertEqual(
            self.client.get(URL, {"indicator": self.indicator.pk}).data["meta"]["edge_count"],
            1,
        )
        for params in (
            {"relationship_type": "bogus"},
            {"confidence_level": "critical"},
            {"actor": "abc"},
            {"actor": 0},
            {"evidence": -1},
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

    def test_empty_dataset(self):
        for model in (Relationship, Activity, Evidence, Indicator, ThreatActor):
            model.objects.all().delete()
        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["nodes"], [])
        self.assertEqual(response.data["edges"], [])
        self.assertEqual(response.data["meta"]["node_count"], 0)
        self.assertEqual(response.data["meta"]["edge_count"], 0)
