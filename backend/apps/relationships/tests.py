from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.actors.models import ThreatActor
from apps.intelligence.models import Evidence, Indicator

from .models import Relationship

URL = "/api/relationships/"


class RelationshipAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = get_user_model().objects.create_user(
            username="staff_rel", password="test-pass-123", is_staff=True
        )
        self.actor = ThreatActor.objects.create(name="Crimson Fox")
        self.indicator = Indicator.objects.create(
            indicator_type="domain", value="simulated-example.com"
        )
        self.evidence = Evidence.objects.create(
            title="Simulated Report",
            source_name="Simulated Dataset",
            data_classification="simulated",
        )

    def test_anonymous_read_only(self):
        Relationship.objects.create(
            relationship_type="uses",
            actor=self.actor,
            indicator=self.indicator,
            evidence=self.evidence,
        )
        self.assertEqual(self.client.get(URL).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(URL, {"relationship_type": "uses"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_crud_filters_and_validation(self):
        self.client.force_authenticate(user=self.staff)

        invalid = self.client.post(URL, {"relationship_type": "uses"}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        created = self.client.post(
            URL,
            {
                "relationship_type": "uses",
                "description": "Public report association (not identity proof)",
                "confidence_level": "medium",
                "actor": self.actor.pk,
                "indicator": self.indicator.pk,
                "evidence": self.evidence.pk,
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        pk = created.data["id"]

        filtered = self.client.get(
            URL, {"relationship_type": "uses", "actor": self.actor.pk}
        )
        self.assertEqual(filtered.data["count"], 1)

        patched = self.client.patch(
            f"{URL}{pk}/", {"confidence_level": "high"}, format="json"
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.delete(f"{URL}{pk}/").status_code, status.HTTP_204_NO_CONTENT
        )
