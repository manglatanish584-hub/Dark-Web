from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import ThreatActor

URL = "/api/actors/"


class ThreatActorAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = get_user_model().objects.create_user(
            username="staff_actor", password="test-pass-123", is_staff=True
        )

    def test_anonymous_can_read_but_not_write(self):
        actor = ThreatActor.objects.create(name="Crimson Fox", confidence_level="high")

        response = self.client.get(URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["name"], "Crimson Fox")
        self.assertEqual(
            self.client.get(f"{URL}{actor.pk}/").status_code, status.HTTP_200_OK
        )

        self.assertEqual(
            self.client.post(URL, {"name": "New Actor"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f"{URL}{actor.pk}/", {"description": "x"}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f"{URL}{actor.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_full_crud(self):
        self.client.force_authenticate(user=self.staff)

        created = self.client.post(
            URL,
            {"name": "Night Viper", "aliases": "NV", "confidence_level": "medium"},
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        pk = created.data["id"]

        updated = self.client.patch(f"{URL}{pk}/", {"confidence_level": "high"})
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(f"{URL}{pk}/").data["confidence_level"], "high")

        self.assertEqual(
            self.client.delete(f"{URL}{pk}/").status_code, status.HTTP_204_NO_CONTENT
        )
        self.assertEqual(
            self.client.get(f"{URL}{pk}/").status_code, status.HTTP_404_NOT_FOUND
        )

    def test_search_filter_and_pagination(self):
        for index in range(3):
            ThreatActor.objects.create(
                name=f"Actor {index}",
                confidence_level="high" if index < 2 else "low",
            )

        search = self.client.get(URL, {"search": "Actor 1"})
        self.assertEqual(search.data["count"], 1)

        filtered = self.client.get(
            URL, {"confidence_level": "high", "page_size": 1, "page": 2}
        )
        self.assertEqual(filtered.data["count"], 2)
        self.assertEqual(len(filtered.data["results"]), 1)

    def test_invalid_choice_rejected(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            URL, {"name": "Valid Name", "confidence_level": "unknown"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("confidence_level", response.data)
