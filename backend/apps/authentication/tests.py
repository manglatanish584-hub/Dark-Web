"""Tests for SPA session login, logout, CSRF and permission preservation."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

CSRF_URL = "/api/auth/csrf/"
ME_URL = "/api/auth/me/"
LOGIN_URL = "/api/auth/login/"
LOGOUT_URL = "/api/auth/logout/"
REPORTS_URL = "/api/reports/"


class AuthenticationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient(HTTP_HOST="localhost", enforce_csrf_checks=True)
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="auth_staff", password="StrongPass!2026", is_staff=True
        )
        self.analyst = User.objects.create_user(
            username="auth_analyst", password="AnalystPass!2026", is_staff=False
        )

    def _csrf_token(self, client=None):
        client = client or self.client
        response = client.get(CSRF_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.cookies["csrftoken"].value

    def _login(self, username, password, client=None):
        client = client or self.client
        token = self._csrf_token(client)
        return client.post(
            LOGIN_URL,
            {"username": username, "password": password},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

    def test_csrf_endpoint_sets_cookie(self):
        response = self.client.get(CSRF_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("csrftoken", response.cookies)
        self.assertTrue(response.cookies["csrftoken"].value)

    def test_me_anonymous(self):
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"authenticated": False, "user": None})

    def test_login_success_sets_session_and_minimal_user_payload(self):
        response = self._login("auth_staff", "StrongPass!2026")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["authenticated"], True)
        self.assertEqual(
            response.data["user"],
            {
                "id": self.staff.pk,
                "username": "auth_staff",
                "first_name": "",
                "last_name": "",
                "is_staff": True,
                "is_superuser": False,
            },
        )
        self.assertIn("sessionid", response.cookies)
        self.assertNotIn("password", response.data["user"])

        me = self.client.get(ME_URL)
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["authenticated"], True)
        self.assertEqual(me.data["user"]["username"], "auth_staff")

    def test_login_invalid_credentials(self):
        response = self._login("auth_staff", "WrongPassword!2026")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["detail"], "Invalid username or password.")
        self.assertNotIn("sessionid", response.cookies)
        self.assertEqual(self.client.get(ME_URL).data["authenticated"], False)

    def test_login_inactive_user_rejected(self):
        self.staff.is_active = False
        self.staff.save()
        response = self._login("auth_staff", "StrongPass!2026")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(ME_URL).data["authenticated"], False)

    def test_login_missing_or_blank_fields_rejected(self):
        token = self._csrf_token()
        for payload in (
            {},
            {"username": "auth_staff"},
            {"password": "StrongPass!2026"},
            {"username": "   ", "password": "StrongPass!2026"},
            {"username": "auth_staff", "password": ""},
        ):
            response = self.client.post(
                LOGIN_URL, payload, format="json", HTTP_X_CSRFTOKEN=token
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(self.client.get(ME_URL).data["authenticated"], False)

    def test_logout_clears_session(self):
        self.assertEqual(
            self._login("auth_staff", "StrongPass!2026").status_code,
            status.HTTP_200_OK,
        )
        logout_response = self.client.post(
            LOGOUT_URL,
            format="json",
            HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value,
        )
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)
        self.assertEqual(logout_response.data, {"authenticated": False, "user": None})
        self.assertEqual(self.client.get(ME_URL).data["authenticated"], False)
        self.assertEqual(
            self.client.get(REPORTS_URL).status_code, status.HTTP_403_FORBIDDEN
        )

    def test_logout_requires_csrf_when_authenticated(self):
        self.assertEqual(
            self._login("auth_staff", "StrongPass!2026").status_code,
            status.HTTP_200_OK,
        )
        response = self.client.post(LOGOUT_URL, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(ME_URL).data["authenticated"], True)

    def test_login_over_existing_session_requires_csrf(self):
        self.assertEqual(
            self._login("auth_staff", "StrongPass!2026").status_code,
            status.HTTP_200_OK,
        )
        response = self.client.post(
            LOGIN_URL,
            {"username": "auth_analyst", "password": "AnalystPass!2026"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(ME_URL).data["user"]["username"], "auth_staff")

    def test_anonymous_api_access_enforced(self):
        self.assertEqual(
            self.client.get(REPORTS_URL).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.post(
                "/api/reports/generate/", {}, format="json",
                HTTP_X_CSRFTOKEN=self._csrf_token(),
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/actors/").status_code, status.HTTP_200_OK
        )

    def test_normal_user_does_not_gain_staff_permissions(self):
        self.assertEqual(
            self._login("auth_analyst", "AnalystPass!2026").status_code,
            status.HTTP_200_OK,
        )
        self.assertFalse(self.client.get(ME_URL).data["user"]["is_staff"])
        token = self.client.cookies["csrftoken"].value
        self.assertEqual(
            self.client.post(
                "/api/reports/generate/", {"save": False}, format="json",
                HTTP_X_CSRFTOKEN=token,
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(REPORTS_URL).status_code, status.HTTP_200_OK
        )
        self.assertEqual(self.client.get(REPORTS_URL).data["count"], 0)

    def test_staff_report_operations_after_login(self):
        self.assertEqual(
            self._login("auth_staff", "StrongPass!2026").status_code,
            status.HTTP_200_OK,
        )
        token = self.client.cookies["csrftoken"].value
        created = self.client.post(
            "/api/reports/generate/",
            {"title": "Auth Staff Report", "save": True},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        report_id = created.data["id"]
        self.assertEqual(
            self.client.get(REPORTS_URL).data["count"], 1
        )
        self.assertEqual(
            self.client.delete(
                f"/api/reports/{report_id}/", HTTP_X_CSRFTOKEN=token
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_expired_session_is_detected(self):
        self.assertEqual(
            self._login("auth_staff", "StrongPass!2026").status_code,
            status.HTTP_200_OK,
        )
        self.assertTrue(self.client.get(ME_URL).data["authenticated"])
        session = self.client.session
        session.flush()
        session.save()
        self.assertEqual(self.client.get(ME_URL).data["authenticated"], False)
        self.assertEqual(
            self.client.get(REPORTS_URL).status_code, status.HTTP_403_FORBIDDEN
        )
