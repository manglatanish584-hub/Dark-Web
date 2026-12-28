"""Automated tests for the Feed Management foundation (15 required categories).

All data is local/mocked; no external API is contacted.
"""

import os
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.intelligence.models import Evidence, Indicator, IndicatorType
from apps.relationships.models import Relationship

from .models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    FeedSource,
    FeedSyncRun,
    FeedSyncRunStatus,
    sanitize_error_summary,
    sanitize_raw_metadata,
)

SOURCES_URL = "/api/feeds/sources/"
RUNS_URL = "/api/feeds/sync-runs/"
EXTERNAL_URL = "/api/feeds/external-indicators/"
SECRET_SENTINEL = "SUPER_SECRET_SENTINEL_TOKEN_987654321!"
REDACTED_MARKER = "[redacted]"


class FeedFoundationBase(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="feed_staff", password="pass12345", is_staff=True
        )
        self.non_staff = User.objects.create_user(
            username="feed_analyst", password="pass12345", is_staff=False
        )
        self.client = APIClient(HTTP_HOST="localhost")

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def make_source(self, slug="cisa-kev", **overrides):
        defaults = {
            "name": "CISA KEV",
            "slug": slug,
            "description": "Public CC0 catalog definition.",
            "enabled": True,
            "authentication_required": False,
            "credential_env_var_name": "",
        }
        defaults.update(overrides)
        source = FeedSource(**defaults)
        source.full_clean()
        source.save()
        return source


class ModelValidationTests(FeedFoundationBase):
    """Category 1: Model creation and validation."""

    def test_feed_source_creation_and_validation(self):
        source = self.make_source(sync_interval_minutes=60)
        self.assertEqual(FeedSource.objects.count(), 1)
        self.assertTrue(source.enabled)
        self.assertEqual(source.sync_interval_minutes, 60)
        self.assertIsNone(source.last_synced_at)

        auth_source = self.make_source(
            slug="urlhaus",
            name="URLhaus",
            authentication_required=True,
            credential_env_var_name="URLHAUS_AUTH_KEY",
            enabled=False,
        )
        auth_source.full_clean()
        self.assertEqual(auth_source.credential_env_var_name, "URLHAUS_AUTH_KEY")

    def test_feed_source_requires_env_var_name_for_auth(self):
        source = FeedSource(
            name="Broken", slug="broken", authentication_required=True
        )
        with self.assertRaises(ValidationError) as ctx:
            source.full_clean()
        self.assertIn("credential_env_var_name", ctx.exception.message_dict)

    def test_feed_source_rejects_secret_like_env_var_name(self):
        source = FeedSource(
            name="Broken",
            slug="broken",
            authentication_required=True,
            credential_env_var_name=SECRET_SENTINEL,
        )
        with self.assertRaises(ValidationError) as ctx:
            source.full_clean()
        self.assertIn("credential_env_var_name", ctx.exception.message_dict)

    def test_feed_source_sync_interval_bounds(self):
        for invalid in (0, 1, 10081):
            source = FeedSource(
                name="Bad interval", slug="bad-interval", sync_interval_minutes=invalid
            )
            with self.assertRaises(ValidationError):
                source.full_clean()

    def test_sync_run_status_timestamp_and_counter_validation(self):
        source = self.make_source()
        now = timezone.now()
        pending = FeedSyncRun(feed_source=source, status=FeedSyncRunStatus.PENDING)
        pending.full_clean()
        pending.save()

        invalid_pending = FeedSyncRun(
            feed_source=source,
            status=FeedSyncRunStatus.PENDING,
            records_fetched=3,
        )
        with self.assertRaises(ValidationError):
            invalid_pending.full_clean()

        invalid_running = FeedSyncRun(
            feed_source=source,
            status=FeedSyncRunStatus.RUNNING,
            finished_at=now,
        )
        with self.assertRaises(ValidationError):
            invalid_running.full_clean()

        invalid_finished = FeedSyncRun(
            feed_source=source,
            status=FeedSyncRunStatus.SUCCESS,
            started_at=now,
            finished_at=now - timedelta(seconds=1),
        )
        with self.assertRaises(ValidationError):
            invalid_finished.full_clean()

        valid_finished = FeedSyncRun(
            feed_source=source,
            status=FeedSyncRunStatus.PARTIAL,
            started_at=now - timedelta(minutes=1),
            finished_at=now,
            records_fetched=10,
            records_created=5,
            error_summary="Auth-Key: " + SECRET_SENTINEL,
        )
        valid_finished.full_clean()
        self.assertNotIn(SECRET_SENTINEL, valid_finished.error_summary)
        self.assertIn(REDACTED_MARKER, valid_finished.error_summary)

    def test_sanitize_error_summary_and_raw_metadata(self):
        self.assertEqual(sanitize_error_summary("Bearer " + SECRET_SENTINEL), "Bearer [redacted]")
        self.assertEqual(
            sanitize_error_summary("x" * 2000),
            "x" * 1000,
        )
        with self.assertRaises(ValidationError):
            sanitize_raw_metadata(["not", "an", "object"])
        cleaned = sanitize_raw_metadata(
            {
                "threat": "malware",
                "auth_key": SECRET_SENTINEL,
                "nested": {"api_token": SECRET_SENTINEL, "note": "ok"},
                "tags": ["a", "b"],
            }
        )
        self.assertEqual(cleaned["auth_key"], "[redacted]")
        self.assertEqual(cleaned["nested"]["api_token"], "[redacted]")
        self.assertEqual(cleaned["nested"]["note"], "ok")
        self.assertEqual(cleaned["tags"], ["a", "b"])
        self.assertNotIn(SECRET_SENTINEL, str(cleaned))
        oversized = sanitize_raw_metadata(
            {f"field_{i}": "A" * 400 for i in range(30)}
        )
        self.assertEqual(oversized, {"[truncated_payload]": True, "reason": "metadata_size_limit"})



class ConstraintTests(FeedFoundationBase):
    """Categories 2, 3, 4: Uniqueness and database constraints."""

    def test_unique_source_slug(self):
        self.make_source(slug="cisa-kev")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeedSource.objects.create(name="Duplicate", slug="cisa-kev")
        duplicate = FeedSource(name="Duplicate", slug="cisa-kev")
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_sync_run_status_and_counter_db_constraints(self):
        source = self.make_source()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeedSyncRun.objects.create(feed_source=source, status="bogus")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeedSyncRun.objects.create(
                    feed_source=source,
                    status=FeedSyncRunStatus.SUCCESS,
                    records_created=-1,
                )

    def test_external_ref_unique_feed_source_external_id(self):
        source = self.make_source(slug="cisa-kev")
        other = self.make_source(slug="urlhaus", name="URLhaus")
        ExternalIndicatorRef.objects.create(
            feed_source=source,
            external_id="CVE-2026-0001",
            external_type=ExternalIndicatorType.CVE,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExternalIndicatorRef.objects.create(
                    feed_source=source, external_id="CVE-2026-0001"
                )
        # Same external ID from a different source is allowed.
        ExternalIndicatorRef.objects.create(
            feed_source=other, external_id="CVE-2026-0001"
        )
        self.assertEqual(ExternalIndicatorRef.objects.count(), 2)

    def test_external_ref_indicator_nullable_and_no_cve_indicator_type(self):
        """CVE refs do not fabricate Indicator rows; `cve` is not an IndicatorType."""
        source = self.make_source()
        indicator = Indicator.objects.create(
            indicator_type=IndicatorType.DOMAIN, value="simulated.example"
        )
        linked = ExternalIndicatorRef.objects.create(
            feed_source=source,
            indicator=indicator,
            external_id="ext-1",
            external_type=ExternalIndicatorType.DOMAIN,
        )
        cve_ref = ExternalIndicatorRef.objects.create(
            feed_source=source,
            external_id="CVE-2026-0002",
            external_type=ExternalIndicatorType.CVE,
        )
        self.assertEqual(linked.indicator, indicator)
        self.assertIsNone(cve_ref.indicator)
        self.assertNotIn("cve", IndicatorType.values)
        self.assertEqual(Indicator.objects.count(), 1)

    def test_external_ref_date_order_and_raw_metadata_validation(self):
        source = self.make_source()
        now = timezone.now()
        bad = ExternalIndicatorRef(
            feed_source=source,
            external_id="ext-bad",
            source_first_seen=now,
            source_last_seen=now - timedelta(days=1),
            raw_metadata=["invalid"],
        )
        with self.assertRaises(ValidationError) as ctx:
            bad.full_clean()
        self.assertIn("source_last_seen", ctx.exception.message_dict)
        self.assertIn("raw_metadata", ctx.exception.message_dict)


class FeedApiTests(FeedFoundationBase):
    def setUp(self):
        super().setUp()
        self.source = self.make_source()
        self.disabled = self.make_source(
            slug="threatfox", name="ThreatFox", enabled=False
        )
        self.run = FeedSyncRun.objects.create(
            feed_source=self.source,
            status=FeedSyncRunStatus.PENDING,
            triggered_by=self.staff,
        )
        self.indicator = Indicator.objects.create(
            indicator_type=IndicatorType.DOMAIN, value="feed-sample.example"
        )
        self.ref = ExternalIndicatorRef.objects.create(
            feed_source=self.source,
            indicator=self.indicator,
            external_id="ext-domain-1",
            external_type=ExternalIndicatorType.DOMAIN,
            provenance_url="https://example.org/public/report",
            raw_metadata={"threat": "simulated-test", "auth_key": SECRET_SENTINEL},
        )

    """Category 5: Feed source listing."""

    def test_list_sources(self):
        self.auth(self.staff)
        res = self.client.get(SOURCES_URL)
        self.assertEqual(res.status_code, 200)
        slugs = [row["slug"] for row in res.data["results"]]
        self.assertEqual(sorted(slugs), ["cisa-kev", "threatfox"])
        self.assertEqual(res.data["count"], 2)

        res = self.client.get(SOURCES_URL + "?enabled=true")
        self.assertEqual([row["slug"] for row in res.data["results"]], ["cisa-kev"])
        res = self.client.get(SOURCES_URL + "?enabled=invalid")
        self.assertEqual(res.data["count"], 0)

    """Category 6: Sync history listing."""

    def test_list_sync_runs(self):
        self.auth(self.staff)
        res = self.client.get(RUNS_URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        row = res.data["results"][0]
        self.assertEqual(row["status"], "pending")
        self.assertEqual(row["triggered_by"], self.staff.pk)
        self.assertEqual(row["triggered_by_username"], "feed_staff")
        self.assertEqual(row["feed_source_slug"], "cisa-kev")

        res = self.client.get(RUNS_URL + f"?feed_source={self.disabled.pk}&status=pending")
        self.assertEqual(res.data["count"], 0)
        res = self.client.get(RUNS_URL + "?status=pending")
        self.assertEqual(res.data["count"], 1)

    """Category 7: External indicator reference listing."""

    def test_list_external_indicators(self):
        self.auth(self.staff)
        res = self.client.get(EXTERNAL_URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        row = res.data["results"][0]
        self.assertEqual(row["external_id"], "ext-domain-1")
        self.assertEqual(row["data_classification"], "public")
        self.assertEqual(row["feed_source_slug"], "cisa-kev")
        self.assertEqual(row["indicator_value"], "feed-sample.example")
        self.assertEqual(row["raw_metadata"]["auth_key"], "[redacted]")

        res = self.client.get(EXTERNAL_URL + "?external_type=url")
        self.assertEqual(res.data["count"], 0)
        res = self.client.get(EXTERNAL_URL + "?external_type=domain")
        self.assertEqual(res.data["count"], 1)

    """Category 8: Staff-only access."""

    def test_staff_can_read_all_feed_endpoints(self):
        self.auth(self.staff)
        for url in (SOURCES_URL, RUNS_URL, EXTERNAL_URL):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, url)
            self.assertIn("results", res.data)

    def test_no_client_writes_to_sources_or_external_refs(self):
        self.auth(self.staff)
        self.assertEqual(self.client.post(SOURCES_URL, {"name": "X"}).status_code, 405)
        # Detail routes are not exposed at all (no update/delete of definitions).
        self.assertEqual(
            self.client.patch(f"{SOURCES_URL}{self.source.pk}/", {"enabled": True}).status_code,
            404,
        )
        self.assertEqual(self.client.delete(f"{SOURCES_URL}{self.source.pk}/").status_code, 404)
        self.assertEqual(self.client.post(EXTERNAL_URL, {}).status_code, 405)
        self.assertEqual(
            self.client.delete(f"{EXTERNAL_URL}{self.ref.pk}/").status_code, 404
        )

    """Category 9: Anonymous access rejection."""

    def test_anonymous_access_rejected(self):
        self.client.force_authenticate(user=None)
        for url in (SOURCES_URL, RUNS_URL, EXTERNAL_URL):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(
            self.client.post(RUNS_URL, {"feed_source": self.source.pk}).status_code, 403
        )
        self.assertEqual(FeedSyncRun.objects.count(), 1)

    """Category 10: Non-staff access rejection."""

    def test_non_staff_access_rejected(self):
        self.auth(self.non_staff)
        for url in (SOURCES_URL, RUNS_URL, EXTERNAL_URL):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(
            self.client.post(RUNS_URL, {"feed_source": self.source.pk}).status_code, 403
        )
        self.assertEqual(FeedSyncRun.objects.count(), 1)

    """Category 11: Pending sync-run creation."""

    def test_create_pending_sync_run_by_id(self):
        self.auth(self.staff)
        res = self.client.post(RUNS_URL, {"feed_source": self.source.pk}, format="json")
        self.assertEqual(res.status_code, 202)
        self.assertFalse(res.data["execution_implemented"])
        self.assertIn("not implemented", res.data["message"])
        run = res.data["run"]
        self.assertEqual(run["status"], "pending")
        self.assertEqual(run["feed_source"], self.source.pk)
        self.assertEqual(run["triggered_by"], self.staff.pk)
        self.assertEqual(run["records_fetched"], 0)
        self.assertEqual(run["records_created"], 0)
        self.assertIsNone(run["started_at"])
        self.assertIsNone(run["finished_at"])
        self.assertEqual(run["error_summary"], "")
        self.assertEqual(FeedSyncRun.objects.count(), 2)

    def test_create_pending_sync_run_by_slug(self):
        self.auth(self.staff)
        res = self.client.post(RUNS_URL, {"source_slug": "cisa-kev"}, format="json")
        self.assertEqual(res.status_code, 202)
        self.assertEqual(res.data["run"]["status"], "pending")
        self.assertEqual(res.data["run"]["triggered_by"], self.staff.pk)

    def test_create_rejects_forged_results_and_unknown_fields(self):
        self.auth(self.staff)
        for body in (
            {"feed_source": self.source.pk, "status": "success", "records_created": 999},
            {"feed_source": self.source.pk, "raw_metadata": {"hacked": True}},
            {"feed_source": self.source.pk, "source_slug": "cisa-kev"},
            {"feed_source": self.source.pk, "triggered_by": self.non_staff.pk},
            {},
            {"source_slug": "does-not-exist"},
        ):
            res = self.client.post(RUNS_URL, body, format="json")
            self.assertEqual(res.status_code, 400, body)
        self.assertEqual(FeedSyncRun.objects.count(), 1)

    """Category 12: Disabled source rejection."""

    def test_disabled_source_rejected(self):
        self.auth(self.staff)
        res = self.client.post(RUNS_URL, {"feed_source": self.disabled.pk}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("disabled", str(res.data).lower())
        self.assertEqual(FeedSyncRun.objects.count(), 1)

    """Category 13: Secret values never appearing in API responses."""

    def test_secret_values_never_appear_in_api_responses(self):
        env_values = {
            "URLHAUS_AUTH_KEY": SECRET_SENTINEL,
            "THREATFOX_AUTH_KEY": SECRET_SENTINEL,
            "OTX_API_KEY": SECRET_SENTINEL,
        }
        self.make_source(
            slug="urlhaus",
            name="URLhaus",
            authentication_required=True,
            credential_env_var_name="URLHAUS_AUTH_KEY",
        )
        FeedSyncRun.objects.create(
            feed_source=self.source,
            status=FeedSyncRunStatus.FAILED,
            started_at=timezone.now() - timedelta(minutes=1),
            finished_at=timezone.now(),
            error_summary="Request failed with Auth-Key: " + SECRET_SENTINEL,
        )
        with patch.dict(os.environ, env_values):
            self.auth(self.staff)
            expected_counts = {SOURCES_URL: 3, RUNS_URL: 2, EXTERNAL_URL: 1}
            for url, expected in expected_counts.items():
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200)
                self.assertNotIn(SECRET_SENTINEL, res.content.decode("utf-8"), url)
                self.assertEqual(res.data["count"], expected, url)
            sources = self.client.get(SOURCES_URL).data["results"]
            env_names = {row["credential_env_var_name"] for row in sources}
            self.assertIn("URLHAUS_AUTH_KEY", env_names)
            self.assertNotIn(SECRET_SENTINEL, env_names)
            runs = self.client.get(RUNS_URL).data["results"]
            self.assertTrue(
                any("[redacted]" in row["error_summary"] for row in runs)
            )


class SeedCommandTests(FeedFoundationBase):
    """Category 14: Seed command idempotency."""

    def test_seed_command_idempotent_and_preserves_operational_settings(self):
        call_command("seed_feed_sources", verbosity=0)
        self.assertEqual(FeedSource.objects.count(), 4)
        self.assertEqual(
            set(FeedSource.objects.values_list("slug", flat=True)),
            {"cisa-kev", "urlhaus", "threatfox", "alienvault-otx"},
        )
        self.assertFalse(FeedSource.objects.filter(enabled=True).exists())
        self.assertIsNone(
            FeedSource.objects.get(slug="cisa-kev").last_synced_at
        )
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)

        # Simulate a staff-operational setting, then rerun the seed command.
        source = FeedSource.objects.get(slug="cisa-kev")
        source.enabled = True
        source.sync_interval_minutes = 120
        source.last_synced_at = timezone.now()
        source.save()

        call_command("seed_feed_sources", verbosity=0)
        self.assertEqual(FeedSource.objects.count(), 4)
        source.refresh_from_db()
        self.assertTrue(source.enabled)
        self.assertEqual(source.sync_interval_minutes, 120)
        self.assertIsNotNone(source.last_synced_at)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)


class DemoPreservationTests(FeedFoundationBase):
    """Category 15: Existing demo records remaining unchanged."""

    def test_demo_records_unchanged_by_seed_and_pending_run(self):
        indicator = Indicator.objects.create(
            indicator_type=IndicatorType.DOMAIN,
            value="demo-simulated.example",
            description="[FICTIONAL DEMO SIMULATED DATA - NOT A REAL THREAT] Demo indicator.",
            confidence_level="high",
        )
        evidence = Evidence.objects.create(
            title="Demo evidence",
            source_name="Simulated dataset",
            description="[FICTIONAL DEMO SIMULATED DATA] Original analyst text.",
            data_classification="simulated",
        )
        before_indicator = {
            "value": indicator.value,
            "description": indicator.description,
            "confidence_level": indicator.confidence_level,
        }
        before_evidence = {
            "title": evidence.title,
            "description": evidence.description,
            "source_name": evidence.source_name,
            "data_classification": evidence.data_classification,
        }

        call_command("seed_feed_sources", verbosity=0)
        enabled = FeedSource.objects.get(slug="cisa-kev")
        enabled.enabled = True
        enabled.save(update_fields=["enabled"])
        self.auth(self.staff)
        res = self.client.post(RUNS_URL, {"source_slug": "cisa-kev"}, format="json")
        self.assertEqual(res.status_code, 202)

        indicator.refresh_from_db()
        evidence.refresh_from_db()
        self.assertEqual(
            {
                "value": indicator.value,
                "description": indicator.description,
                "confidence_level": indicator.confidence_level,
            },
            before_indicator,
        )
        self.assertEqual(
            {
                "title": evidence.title,
                "description": evidence.description,
                "source_name": evidence.source_name,
                "data_classification": evidence.data_classification,
            },
            before_evidence,
        )
        self.assertEqual(Evidence.objects.filter(data_classification="public").count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)
        self.assertEqual(Relationship.objects.count(), 0)
