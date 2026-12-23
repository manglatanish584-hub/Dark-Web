from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor

from .models import Activity, Evidence, Indicator

INDICATORS_URL = "/api/intelligence/indicators/"
EVIDENCE_URL = "/api/intelligence/evidence/"
ACTIVITIES_URL = "/api/intelligence/activities/"


class BaseIntelligenceAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = get_user_model().objects.create_user(
            username="staff_intel", password="test-pass-123", is_staff=True
        )


class IndicatorAPITests(BaseIntelligenceAPITest):
    def test_anonymous_read_only(self):
        Indicator.objects.create(indicator_type="domain", value="example.com")
        self.assertEqual(self.client.get(INDICATORS_URL).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(
                INDICATORS_URL, {"indicator_type": "domain", "value": "test.com"}
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_model_validation_and_duplicate_prevention(self):
        self.client.force_authenticate(user=self.staff)

        bad = self.client.post(
            INDICATORS_URL, {"indicator_type": "ip", "value": "not-an-ip"}
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("value", bad.data)

        created = self.client.post(
            INDICATORS_URL, {"indicator_type": "domain", "value": " Example.COM "}
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["value"], "example.com")

        duplicate = self.client.post(
            INDICATORS_URL, {"indicator_type": "domain", "value": "EXAMPLE.COM"}
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        # Updating the same record without changing its value must succeed.
        pk = created.data["id"]
        updated = self.client.patch(
            f"{INDICATORS_URL}{pk}/", {"description": "public sample"}
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)

        deleted = self.client.delete(f"{INDICATORS_URL}{pk}/")
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_search_and_type_filter(self):
        Indicator.objects.create(indicator_type="domain", value="public-example.com")
        Indicator.objects.create(indicator_type="ip", value="203.0.113.10")

        filtered = self.client.get(INDICATORS_URL, {"indicator_type": "ip"})
        self.assertEqual(filtered.data["count"], 1)
        self.assertEqual(filtered.data["results"][0]["value"], "203.0.113.10")

        searched = self.client.get(INDICATORS_URL, {"search": "public-example"})
        self.assertEqual(searched.data["count"], 1)


class EvidenceAPITests(BaseIntelligenceAPITest):
    def test_read_filter_and_staff_create(self):
        Evidence.objects.create(
            title="Public Advisory",
            source_name="Public CERT",
            data_classification="public",
        )
        Evidence.objects.create(
            title="Simulated Note",
            source_name="Simulated Dataset",
            data_classification="simulated",
        )
        self.assertEqual(self.client.get(EVIDENCE_URL).data["count"], 2)
        self.assertEqual(
            self.client.get(EVIDENCE_URL, {"data_classification": "simulated"}).data["count"],
            1,
        )
        self.assertEqual(
            self.client.post(EVIDENCE_URL, {"title": "x"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.staff)
        created = self.client.post(
            EVIDENCE_URL,
            {
                "title": "Fictional Report",
                "source_name": "Simulated Dataset",
                "data_classification": "simulated",
            },
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["source_url"], "")


class ActivityAPITests(BaseIntelligenceAPITest):
    def test_m2m_write_read_and_validation(self):
        self.client.force_authenticate(user=self.staff)
        actor = ThreatActor.objects.create(name="Azure Mantis")
        indicator = Indicator.objects.create(
            indicator_type="file_hash", value="a" * 64
        )
        evidence = Evidence.objects.create(
            title="Simulated Evidence",
            source_name="Simulated Dataset",
            data_classification="simulated",
        )

        created = self.client.post(
            ACTIVITIES_URL,
            {
                "title": "Simulated Campaign",
                "activity_type": "campaign",
                "event_date": str(timezone.localdate()),
                "actors": [actor.pk],
                "indicators": [indicator.pk],
                "evidence": [evidence.pk],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["actors"], [actor.pk])
        self.assertEqual(created.data["indicators"], [indicator.pk])
        self.assertEqual(created.data["evidence"], [evidence.pk])

        pk = created.data["id"]
        self.assertEqual(
            self.client.get(ACTIVITIES_URL, {"actor": actor.pk}).data["count"], 1
        )
        self.assertEqual(
            self.client.patch(
                f"{ACTIVITIES_URL}{pk}/", {"title": "Updated Campaign"}
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(f"{ACTIVITIES_URL}{pk}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_future_event_date_rejected(self):
        self.client.force_authenticate(user=self.staff)
        future = timezone.localdate() + timezone.timedelta(days=5)
        response = self.client.post(
            ACTIVITIES_URL,
            {"title": "Future", "event_date": str(future)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("event_date", response.data)
