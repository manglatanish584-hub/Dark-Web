"""Tests for the defensive TF-IDF similarity engine and read-only API."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.relationships.models import Relationship

from .similarity import (
    ASSOCIATION_DISCLAIMER,
    MAX_TOP_K,
    build_corpus,
    find_similar,
    sparse_cosine_similarity,
    suggest_associations,
)
from .text_utils import FICTIONAL_MARKER, CUSTOM_STOP_WORDS, clean_text

URL = "/api/analysis/similarities/"


class PreprocessingTests(TestCase):
    def test_removes_marker_boilerplate_and_stop_words(self):
        raw = (
            f"{FICTIONAL_MARKER} Fictional Report B - Phishing Drill. "
            "Generated locally for testing; no external source. "
            "Simulated phishing drill observed in fictional campaign."
        )
        cleaned = clean_text(raw)
        self.assertNotIn("fictional", cleaned)
        self.assertNotIn("simulated", cleaned)
        self.assertNotIn("report", cleaned)
        self.assertNotIn("generated", cleaned)
        self.assertNotIn("threat", cleaned)
        self.assertIn("phishing", cleaned)
        self.assertIn("drill", cleaned)
        self.assertIn("campaign", cleaned)
        self.assertEqual(cleaned, " ".join(cleaned.split()))

    def test_normalizes_punctuation_and_empty_inputs(self):
        self.assertEqual(clean_text(None), "")
        self.assertEqual(clean_text("   "), "")
        self.assertEqual(clean_text("!!! ... [FICTIONAL SIMULATED DATA - NOT A REAL THREAT]"), "")
        self.assertEqual(clean_text("PHISHING, Drill!"), "phishing drill")
        self.assertNotIn("testing", clean_text("testing only"))
        self.assertTrue(CUSTOM_STOP_WORDS)


class SimilarityEngineTests(TestCase):
    def setUp(self):
        self.evidence = Evidence.objects.create(
            title="Fictional Report B - Phishing Drill",
            source_name="Simulated Dataset (Fictional)",
            description="Simulated phishing drill notes.",
            data_classification="simulated",
        )
        self.activity = Activity.objects.create(
            title="Simulated Phishing Drill",
            description="Simulated phishing drill campaign observation.",
            activity_type="observation",
            event_date=timezone.localdate(),
        )
        self.activity.evidence.add(self.evidence)
        self.actor = ThreatActor.objects.create(
            name="Night Viper (Fictional)",
            description="Simulated phishing themed profile.",
        )
        Relationship.objects.create(
            relationship_type="observed_in",
            actor=self.actor,
            activity=self.activity,
            evidence=self.evidence,
        )
        self.unrelated = Indicator.objects.create(
            indicator_type="domain",
            value="unrelated-example.example",
            description="Reserved domain documentation entry.",
        )

    def test_sparse_cosine_operation(self):
        import numpy as np
        from scipy.sparse import csr_matrix

        a = csr_matrix(np.array([[1.0, 0.0]]))
        b = csr_matrix(np.array([[0.0, 1.0]]))
        same = csr_matrix(np.array([[2.0, 0.0]]))
        self.assertAlmostEqual(float(sparse_cosine_similarity(a, b)[0]), 0.0)
        self.assertAlmostEqual(float(sparse_cosine_similarity(a, same)[0]), 1.0)
        self.assertEqual(len(sparse_cosine_similarity(a, csr_matrix((0, 2)))), 0)

    def test_similarity_ranking_terms_and_evidence(self):
        corpus = build_corpus()
        self.assertFalse(corpus.empty)
        results = find_similar("phishing drill", top_k=5, min_score=0.01)
        self.assertTrue(results)
        self.assertGreater(results[0]["similarity_score"], results[-1]["similarity_score"])
        self.assertIn("phishing", " ".join(results[0]["matching_terms"]))
        self.assertEqual(results[0]["classification"], "possible_association")
        self.assertTrue(results[0]["requires_analyst_review"])
        self.assertIn("not identity proof", results[0]["note"].lower())

        payload = suggest_associations("activity", self.activity.pk, top_k=5)
        self.assertEqual(payload["disclaimer"], ASSOCIATION_DISCLAIMER)
        self.assertTrue(payload["requires_analyst_review"])
        self.assertNotIn(
            ("activity", self.activity.pk),
            [(r["entity_type"], r["id"]) for r in payload["results"]],
        )
        with_evidence = [r for r in payload["results"] if r["supporting_evidence"]]
        self.assertTrue(with_evidence)
        self.assertEqual(
            with_evidence[0]["supporting_evidence"][0]["id"], self.evidence.pk
        )
        self.assertEqual(
            with_evidence[0]["supporting_evidence"][0]["data_classification"],
            "simulated",
        )

    def test_top_k_is_bounded(self):
        results = find_similar("phishing drill", top_k=9999, min_score=0.0)
        self.assertLessEqual(len(results), MAX_TOP_K)

    def test_empty_text_and_empty_corpus(self):
        self.assertEqual(find_similar(""), [])
        self.assertEqual(find_similar("   "), [])
        self.assertEqual(find_similar(FICTIONAL_MARKER + " fictional simulated testing"), [])
        empty_corpus = build_corpus().iloc[0:0]
        self.assertEqual(find_similar("phishing drill", corpus=empty_corpus), [])

    def test_duplicate_text_yields_perfect_score(self):
        first = Activity.objects.create(
            title="Duplicate Narrative",
            description="Identical phishing drill narrative.",
            activity_type="observation",
            event_date=timezone.localdate(),
        )
        second = Activity.objects.create(
            title="Duplicate Narrative",
            description="Identical phishing drill narrative.",
            activity_type="observation",
            event_date=timezone.localdate(),
        )
        corpus = build_corpus()
        query_text = corpus[
            (corpus["entity_type"] == "activity") & (corpus["id"] == first.pk)
        ].iloc[0]["text"]
        results = find_similar(query_text, top_k=10, min_score=0.0)
        matches = [
            r for r in results
            if r["entity_type"] == "activity" and r["id"] in (first.pk, second.pk)
        ]
        self.assertEqual(len(matches), 2)
        for match in matches:
            self.assertEqual(match["similarity_score"], 1.0)

        excluded = find_similar(
            query_text, exclude=("activity", first.pk), top_k=10, min_score=0.0
        )
        self.assertNotIn(
            ("activity", first.pk),
            [(r["entity_type"], r["id"]) for r in excluded],
        )
        self.assertIn(
            ("activity", second.pk),
            [(r["entity_type"], r["id"]) for r in excluded],
        )


class SimilarityAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.evidence = Evidence.objects.create(
            title="Fictional Report B - Phishing Drill",
            source_name="Simulated Dataset (Fictional)",
            data_classification="simulated",
        )
        self.activity = Activity.objects.create(
            title="Simulated Phishing Drill",
            description="Simulated phishing drill campaign observation.",
            activity_type="observation",
            event_date=timezone.localdate(),
        )
        self.activity.evidence.add(self.evidence)

    def test_anonymous_get_record_and_text_queries(self):
        response = self.client.get(
            URL,
            {"entity_type": "activity", "id": self.activity.pk, "top_k": 3},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["disclaimer"], ASSOCIATION_DISCLAIMER)
        self.assertTrue(response.data["requires_analyst_review"])
        self.assertLessEqual(len(response.data["results"]), 3)
        for result in response.data["results"]:
            self.assertEqual(result["classification"], "possible_association")
            self.assertTrue(result["requires_analyst_review"])
            self.assertIn("matching_terms", result)
            self.assertIn("supporting_evidence", result)

        text_response = self.client.get(
            URL, {"text": "phishing drill", "min_score": 0.01}
        )
        self.assertEqual(text_response.status_code, status.HTTP_200_OK)
        self.assertEqual(text_response.data["query"]["mode"], "text")
        self.assertTrue(text_response.data["results"])

    def test_write_methods_are_not_allowed(self):
        # Anonymous writes are denied by ReadOnlyOrAdmin before dispatch.
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(
                getattr(self.client, method)(URL, {"text": "phishing"}).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        # Even staff cannot write: the view implements GET only (405).
        staff = get_user_model().objects.create_user(
            username="staff_analysis", password="test-pass-123", is_staff=True
        )
        self.client.force_authenticate(user=staff)
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(
                getattr(self.client, method)(URL, {"text": "phishing"}).status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )

    def test_query_validation_and_missing_record(self):
        for params in (
            {},
            {"entity_type": "activity"},
            {"id": self.activity.pk},
            {"entity_type": "unknown", "id": self.activity.pk},
            {"entity_type": "activity", "id": self.activity.pk, "top_k": 999},
            {"entity_type": "activity", "id": self.activity.pk, "top_k": 0},
            {"text": "phishing", "min_score": 1.5},
            {"text": "phishing", "entity_type": "activity", "id": self.activity.pk},
        ):
            self.assertEqual(
                self.client.get(URL, params).status_code,
                status.HTTP_400_BAD_REQUEST,
                msg=f"Expected 400 for {params}",
            )

        missing = self.client.get(
            URL, {"entity_type": "activity", "id": 999999}
        )
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)

    def test_endpoint_is_read_only(self):
        before = (
            ThreatActor.objects.count(),
            Indicator.objects.count(),
            Activity.objects.count(),
            Evidence.objects.count(),
            Relationship.objects.count(),
        )
        response = self.client.get(URL, {"text": "phishing drill"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        after = (
            ThreatActor.objects.count(),
            Indicator.objects.count(),
            Activity.objects.count(),
            Evidence.objects.count(),
            Relationship.objects.count(),
        )
        self.assertEqual(before, after)
