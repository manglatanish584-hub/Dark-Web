"""Automated tests for Phase 2 Step 2 (20 required categories).

All data is local/mocked; no live CISA API or external network call is made.
"""

import json
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.common import DataClassification
from apps.intelligence.models import Evidence, Indicator, IndicatorType
from apps.intelligence.timeline import build_timeline
from apps.notifications.models import Notification, NotificationSeverity, NotificationType
from apps.relationships.graph import build_graph
from apps.reports.builder import build_report_data

from .connectors.base import ConnectorValidationError
from .connectors.cisa_kev import (
    FIXTURE_MARKER,
    FIXTURE_SOURCE_NAME,
    CISAKEVConnector,
)
from .models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    FeedSource,
    FeedSyncRun,
    FeedSyncRunStatus,
    RansomwareCampaignUse,
    VULNERABILITY_DISCLAIMER,
    Vulnerability,
    normalize_cve_id,
    sanitize_raw_metadata,
)
from .services import (
    DEFAULT_FIXTURE,
    FIXTURES,
    ServiceValidationError,
    execute_fixture_sync,
    load_fixture_payload,
    preview_feed_sync,
)

VULNERABILITIES_URL = "/api/vulnerabilities/"
RUNS_URL = "/api/feeds/sync-runs/"
EXTERNAL_URL = "/api/feeds/external-indicators/"
SECRET_SENTINEL = "SUPER_SECRET_SENTINEL_TOKEN_987654321!"


def preview_url(slug="cisa-kev"):
    return f"/api/feeds/sources/{slug}/preview/"


def sync_url(slug="cisa-kev"):
    return f"/api/feeds/sources/{slug}/sync/"


class CISAKEVBase(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="kev_staff", password="pass12345", is_staff=True
        )
        self.non_staff = User.objects.create_user(
            username="kev_analyst", password="pass12345", is_staff=False
        )
        self.client = APIClient(HTTP_HOST="localhost")
        call_command("seed_feed_sources", stdout=StringIO())
        self.source = FeedSource.objects.get(slug="cisa-kev")
        self.source.enabled = True
        self.source.save(update_fields=["enabled"])

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def preview(self, payload=None, slug="cisa-kev"):
        return self.client.post(
            preview_url(slug), data=payload or {}, format="json"
        )

    def sync(self, payload=None, slug="cisa-kev"):
        return self.client.post(sync_url(slug), data=payload or {}, format="json")

    def make_demo_records(self):
        """Create a small simulated intelligence baseline (no real CISA data)."""
        indicator = Indicator(
            value="evil-fixture.example",
            indicator_type=IndicatorType.DOMAIN,
            description="Simulated demo indicator.",
        )
        indicator.full_clean()
        indicator.save()
        evidence = Evidence(
            title="Simulated demo evidence",
            source_name="Simulated dataset",
            description="Fictional baseline for regression checks.",
            data_classification=DataClassification.SIMULATED,
        )
        evidence.full_clean()
        evidence.save()
        return indicator, evidence


class Category01CVEIdNormalization(CISAKEVBase):
    """1. Valid CVE ID normalization."""

    def test_normalize_valid_cve_ids(self):
        self.assertEqual(normalize_cve_id("cve-2024-12345"), "CVE-2024-12345")
        self.assertEqual(normalize_cve_id("  cVe-1999-0001  "), "CVE-1999-0001")
        self.assertEqual(normalize_cve_id("CVE-2099-123456789012"), "CVE-2099-123456789012")

    def test_model_full_clean_normalizes_lowercase_cve(self):
        vuln = Vulnerability(cve_id=" cve-2099-9003 ", source=FIXTURE_SOURCE_NAME)
        vuln.full_clean()
        vuln.save()
        self.assertEqual(vuln.cve_id, "CVE-2099-9003")


class Category02InvalidCVEIdRejection(CISAKEVBase):
    """2. Invalid CVE ID rejection."""

    def test_invalid_cve_ids_rejected(self):
        invalid = [
            None,
            "",
            "NOT-A-CVE",
            "CVE-2024-123",
            "CVE-1899-1234",
            "CVE-2100-1234",
            "CVE-2024-00001",
            "CVE-2024-12345; DROP TABLE vulnerabilities",
            "CVE-2024-ABCD",
        ]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    normalize_cve_id(value)
                vuln = Vulnerability(cve_id=value, source=FIXTURE_SOURCE_NAME)
                with self.assertRaises(ValidationError):
                    vuln.full_clean()


class Category03DuplicateCVEPrevention(CISAKEVBase):
    """3. Duplicate CVE prevention."""

    def test_duplicate_cve_rejected_case_insensitively(self):
        Vulnerability.objects.create(cve_id="CVE-2099-9001")
        duplicate = Vulnerability(cve_id="cve-2099-9001")
        with self.assertRaises(ValidationError):
            duplicate.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction_atomic():
                duplicate.save()

    def test_connector_document_duplicate_cve_is_skipped(self):
        payload = load_fixture_payload(DEFAULT_FIXTURE)
        payload["vulnerabilities"].append(dict(payload["vulnerabilities"][0]))
        payload["count"] = len(payload["vulnerabilities"])
        result = CISAKEVConnector(fixture=True).parse(payload)
        self.assertEqual(len(result.records), 3)
        self.assertEqual(result.skipped, 1)


def transaction_atomic():
    from django.db import transaction

    return transaction.atomic()


class Category04VulnerabilityModelCreation(CISAKEVBase):
    """4. Vulnerability model creation, constraints and sanitization."""

    def test_model_fields_defaults_and_constraints(self):
        vuln = Vulnerability(cve_id="CVE-2099-9001")
        vuln.full_clean()
        vuln.save()
        self.assertEqual(vuln.data_classification, DataClassification.PUBLIC)
        self.assertEqual(
            vuln.known_ransomware_campaign_use, RansomwareCampaignUse.UNKNOWN
        )
        self.assertEqual(vuln.raw_metadata, {})
        self.assertIsNotNone(vuln.imported_at)
        self.assertIsNotNone(vuln.created_at)
        self.assertIsNotNone(vuln.updated_at)

        vuln.raw_metadata = {"cwes": [79], "api_key": SECRET_SENTINEL}
        vuln.full_clean()
        vuln.save()
        self.assertEqual(vuln.raw_metadata["cwes"], [79])
        self.assertEqual(vuln.raw_metadata["api_key"], "[redacted]")

        invalid = Vulnerability(
            cve_id="CVE-2099-9009",
            known_ransomware_campaign_use="maybe",
        )
        with self.assertRaises(ValidationError):
            invalid.full_clean()

        invalid_classification = Vulnerability(
            cve_id="CVE-2099-9010", data_classification="unclassified"
        )
        with self.assertRaises(ValidationError):
            invalid_classification.full_clean()

    def test_external_ref_cannot_link_both_indicator_and_vulnerability(self):
        indicator, _ = self.make_demo_records()
        vuln = Vulnerability.objects.create(cve_id="CVE-2099-9001")
        source = FeedSource.objects.get(slug="urlhaus")
        ref = ExternalIndicatorRef(
            feed_source=source,
            external_id="CVE-2099-9001",
            external_type=ExternalIndicatorType.CVE,
            indicator=indicator,
            vulnerability=vuln,
        )
        with self.assertRaises(ValidationError):
            ref.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction_atomic():
                ref.save()


class Category05CISAJSONSchemaParsing(CISAKEVBase):
    """5. CISA JSON schema parsing and field mapping."""

    def test_fixture_normalization_and_field_mapping(self):
        connector = CISAKEVConnector(fixture=True)
        result = connector.parse(load_fixture_payload(DEFAULT_FIXTURE))
        self.assertEqual(len(result.errors), 0)
        self.assertEqual(len(result.records), 3)
        self.assertEqual(result.declared_count, 3)
        self.assertEqual(result.catalog_version, "2099-01-01-TEST-FIXTURE-NOT-REAL")
        self.assertEqual(result.date_released, "2099-01-01")
        self.assertTrue(result.fixture)

        first = result.records[0]
        self.assertEqual(first.external_id, "CVE-2099-9001")
        self.assertEqual(first.external_type, "cve")
        self.assertEqual(first.data_classification, DataClassification.SIMULATED)
        self.assertEqual(first.fields["source"], FIXTURE_SOURCE_NAME)
        self.assertEqual(first.fields["vendor_project"], "Example Corp (Test Fixture)")
        self.assertEqual(first.fields["product"], "FixtureWidget 2099")
        self.assertEqual(first.fields["date_added"], date(2099, 1, 1))
        self.assertEqual(first.fields["due_date"], date(2099, 1, 15))
        self.assertEqual(
            first.fields["known_ransomware_campaign_use"], RansomwareCampaignUse.YES
        )
        self.assertTrue(
            first.fields["vulnerability_description"].startswith(FIXTURE_MARKER)
        )
        self.assertEqual(first.raw_metadata["cwes"], [79, 89])
        self.assertTrue(first.raw_metadata["fixture"])
        self.assertEqual(first.provenance_url, "https://example.invalid/cisa-kev-fixture/CVE-2099-9001")

        by_id = {record.external_id: record for record in result.records}
        self.assertEqual(
            by_id["CVE-2099-9002"].fields["known_ransomware_campaign_use"],
            RansomwareCampaignUse.NO,
        )
        self.assertEqual(by_id["CVE-2099-9003"].external_id, "CVE-2099-9003")
        self.assertEqual(
            by_id["CVE-2099-9003"].fields["known_ransomware_campaign_use"],
            RansomwareCampaignUse.UNKNOWN,
        )
        self.assertNotIn("product", by_id["CVE-2099-9003"].fields)
        self.assertNotIn("vulnerability_description", by_id["CVE-2099-9003"].fields)

    def test_public_connector_domain_is_distinct_from_fixture(self):
        public = CISAKEVConnector(fixture=False)
        self.assertEqual(public.data_classification, DataClassification.PUBLIC)
        self.assertEqual(public.source_name, "CISA KEV")
        with self.assertRaises(ConnectorValidationError):
            public.fetch()


class Category06MissingAndMalformedFields(CISAKEVBase):
    """6. Missing and malformed fields / schema errors."""

    def test_invalid_record_fixture_reports_safe_errors(self):
        result = CISAKEVConnector(fixture=True).parse(
            load_fixture_payload("cisa_kev_invalid_records_fixture")
        )
        self.assertEqual(len(result.records), 2)
        self.assertEqual(len(result.errors), 4)
        self.assertEqual(
            {r.external_id for r in result.records},
            {"CVE-2099-9101", "CVE-2099-9104"},
        )
        self.assertEqual(Vulnerability.objects.count(), 0)

    def test_document_level_validation_errors(self):
        malformed = load_fixture_payload("cisa_kev_malformed_fixture")
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).parse(malformed)
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).parse([])
        payload = load_fixture_payload(DEFAULT_FIXTURE)
        payload["catalogVersion"] = ""
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).parse(payload)
        payload = load_fixture_payload(DEFAULT_FIXTURE)
        payload["count"] = 99
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).parse(payload)
        payload = load_fixture_payload(DEFAULT_FIXTURE)
        payload["dateReleased"] = "not-a-date"
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).parse(payload)

    def test_non_string_field_and_bounded_processing(self):
        payload = load_fixture_payload(DEFAULT_FIXTURE)
        payload["vulnerabilities"][0]["vendorProject"] = 12345
        result = CISAKEVConnector(fixture=True, max_records=2).parse(payload)
        self.assertEqual(len(result.records), 1)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.skipped, 1)
        self.assertTrue(any("Bounded processing" in n for n in result.notices))


class Category07FixtureDryRun(CISAKEVBase):
    """7. Fixture dry-run / preview."""

    def test_preview_reports_creates_without_db_writes(self):
        self.auth(self.staff)
        response = self.preview()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["valid"])
        self.assertEqual(data["mode"], "fixture")
        self.assertEqual(data["summary"]["records_created"], 3)
        self.assertEqual(data["summary"]["records_updated"], 0)
        self.assertEqual(data["summary"]["records_failed"], 0)
        self.assertEqual(len(data["to_create"]), 3)
        self.assertEqual(data["disclaimer"], VULNERABILITY_DISCLAIMER)
        self.assertTrue(data["no_external_api_called"])
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)

    def test_preview_invalid_fixture_returns_400_without_writes(self):
        self.auth(self.staff)
        response = self.preview({"fixture": "cisa_kev_malformed_fixture"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["valid"])
        self.assertGreater(len(response.json()["errors"]), 0)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

    def test_preview_reports_unchanged_after_ingestion(self):
        self.auth(self.staff)
        result = self.sync()
        self.assertEqual(result.status_code, 200)
        self.auth(self.staff)
        response = self.preview()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["summary"]["records_created"], 0)
        self.assertEqual(data["summary"]["records_updated"], 0)
        self.assertEqual(len(data["unchanged"]), 3)


class Category08FixtureIngestion(CISAKEVBase):
    """8. Fixture ingestion and no live network calls."""

    def test_fixture_ingestion_creates_vulnerabilities_and_provenance(self):
        self.auth(self.staff)
        with patch("urllib.request.urlopen", side_effect=AssertionError("network blocked")):
            with patch("socket.create_connection", side_effect=AssertionError("network blocked")):
                response = self.sync()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["no_external_api_called"])
        self.assertEqual(body["disclaimer"], VULNERABILITY_DISCLAIMER)
        run = FeedSyncRun.objects.get(pk=body["run"]["id"])
        self.assertEqual(run.status, FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run.triggered_by, self.staff)
        self.assertEqual(Vulnerability.objects.count(), 3)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 3)
        self.assertEqual(Indicator.objects.count(), 0)
        self.assertIsNotNone(FeedSource.objects.get(slug="cisa-kev").last_synced_at)
        for vuln in Vulnerability.objects.all():
            self.assertEqual(vuln.data_classification, DataClassification.SIMULATED)
            self.assertEqual(vuln.source, FIXTURE_SOURCE_NAME)
            self.assertIn("[TEST FIXTURE", vuln.notes or vuln.vulnerability_description)
        response = self.client.get(VULNERABILITIES_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 3)

    def test_preview_and_sync_never_call_connector_fetch(self):
        with patch.object(CISAKEVConnector, "fetch", side_effect=ConnectorValidationError):
            preview_feed_sync(self.source)
            execute_fixture_sync(self.source, triggered_by=self.staff)


class Category09DuplicateFixtureIngestion(CISAKEVBase):
    """9. Duplicate fixture ingestion / idempotency."""

    def test_sync_twice_is_idempotent(self):
        self.auth(self.staff)
        first = self.sync().json()["run"]
        second = self.sync().json()["run"]
        self.assertEqual(first["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(second["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(
            (first["records_fetched"], first["records_created"], first["records_updated"]),
            (3, 3, 0),
        )
        self.assertEqual(
            (second["records_fetched"], second["records_created"], second["records_updated"]),
            (3, 0, 0),
        )
        self.assertEqual(second["records_skipped"], 0)
        self.assertEqual(second["records_failed"], 0)
        self.assertEqual(Vulnerability.objects.count(), 3)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 3)


class Category10ProvenanceTracking(CISAKEVBase):
    """10. Source-to-record provenance tracking."""

    def test_provenance_ref_and_vulnerability_detail(self):
        self.auth(self.staff)
        self.assertEqual(self.sync().status_code, 200)
        vuln = Vulnerability.objects.get(cve_id="CVE-2099-9001")
        ref = ExternalIndicatorRef.objects.get(feed_source=self.source, external_id=vuln.cve_id)
        self.assertEqual(ref.external_type, ExternalIndicatorType.CVE)
        self.assertEqual(ref.vulnerability, vuln)
        self.assertIsNone(ref.indicator)
        self.assertEqual(
            ref.provenance_url, "https://example.invalid/cisa-kev-fixture/CVE-2099-9001"
        )
        self.assertIsNotNone(ref.source_first_seen)
        self.assertIsNotNone(ref.source_last_seen)
        self.assertTrue(ref.raw_metadata["fixture"])

        detail = self.client.get(f"{VULNERABILITIES_URL}{vuln.pk}/")
        self.assertEqual(detail.status_code, 200)
        data = detail.json()
        self.assertEqual(data["cve_id"], "CVE-2099-9001")
        self.assertEqual(data["data_classification"], "simulated")
        self.assertEqual(data["disclaimer"], VULNERABILITY_DISCLAIMER)
        self.assertEqual(len(data["provenance"]), 1)
        self.assertEqual(data["provenance"][0]["feed_source_slug"], "cisa-kev")
        self.assertEqual(data["provenance"][0]["provenance_url"], ref.provenance_url)

        external = self.client.get(EXTERNAL_URL, {"external_id": "CVE-2099-9001"})
        self.assertEqual(external.status_code, 200)
        self.assertEqual(external.json()["count"], 1)
        ref_data = external.json()["results"][0]
        self.assertEqual(ref_data["vulnerability"], vuln.pk)
        self.assertEqual(ref_data["vulnerability_cve_id"], "CVE-2099-9001")
        self.assertEqual(ref_data["data_classification"], "simulated")

    def test_missing_fields_are_not_invented(self):
        self.auth(self.staff)
        self.sync()
        minimal = Vulnerability.objects.get(cve_id="CVE-2099-9003")
        self.assertEqual(minimal.vendor_project, "Placeholder Org (Test Fixture)")
        self.assertEqual(minimal.product, "")
        self.assertEqual(minimal.vulnerability_description, "")
        self.assertEqual(minimal.required_action, "")
        self.assertIn("[TEST FIXTURE", minimal.notes)
        self.assertIsNone(minimal.due_date)


class Category11AccurateSyncCounters(CISAKEVBase):
    """11. Accurate FeedSyncRun counters."""

    def test_partial_counters_for_malformed_records_fixture(self):
        self.auth(self.staff)
        response = self.sync({"fixture": "cisa_kev_invalid_records_fixture"})
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.PARTIAL)
        self.assertEqual(
            (run["records_fetched"], run["records_created"], run["records_updated"]),
            (2, 2, 0),
        )
        self.assertEqual(run["records_failed"], 4)
        self.assertEqual(run["records_skipped"], 0)
        self.assertEqual(Vulnerability.objects.count(), 2)

    def test_bounded_counters(self):
        self.auth(self.staff)
        response = self.sync({"max_records": 2})
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual((run["records_fetched"], run["records_created"]), (2, 2))
        self.assertEqual(run["records_skipped"], 1)
        self.assertEqual(run["records_failed"], 0)
        self.assertEqual(Vulnerability.objects.count(), 2)

    def test_step1_pending_run_api_remains_unchanged(self):
        self.auth(self.staff)
        response = self.client.post(
            RUNS_URL, {"source_slug": "cisa-kev"}, format="json"
        )
        self.assertEqual(response.status_code, 202)
        body = response.json()
        self.assertFalse(body["execution_implemented"])
        self.assertEqual(body["run"]["status"], FeedSyncRunStatus.PENDING)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 1)

    def test_pending_run_can_be_transitioned_by_sync_endpoint(self):
        self.auth(self.staff)
        pending = self.client.post(
            RUNS_URL, {"source_slug": "cisa-kev"}, format="json"
        ).json()["run"]
        response = self.sync({"pending_run_id": pending["id"]})
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["id"], pending["id"])
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run["records_created"], 3)
        self.assertEqual(FeedSyncRun.objects.count(), 1)


class Category12FailedSyncHandling(CISAKEVBase):
    """12. Failed sync handling, sanitized summaries and notifications."""

    def test_malformed_document_creates_failed_run_and_notification(self):
        self.auth(self.staff)
        response = self.sync({"fixture": "cisa_kev_malformed_fixture"})
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertEqual(run["records_failed"], 1)
        self.assertEqual(run["records_created"], 0)
        self.assertTrue(run["error_summary"])
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)
        self.assertIsNone(FeedSource.objects.get(slug="cisa-kev").last_synced_at)
        notifications = Notification.objects.filter(
            recipient=self.staff, alert_type=NotificationType.SYSTEM
        )
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.first().severity, NotificationSeverity.MEDIUM)
        self.assertIn("No external feed was contacted", notifications.first().message)

    def test_error_summary_redacts_secret_values(self):
        # Force a connector validation error that echoes a credential-like value.
        with patch.object(
            CISAKEVConnector,
            "validate_document",
            side_effect=ConnectorValidationError(f"api_key={SECRET_SENTINEL}"),
        ):
            failed = execute_fixture_sync(self.source, triggered_by=self.staff)
        self.assertEqual(failed.status, FeedSyncRunStatus.FAILED)
        self.assertNotIn(SECRET_SENTINEL, failed.error_summary)
        self.assertIn("[redacted]", failed.error_summary)
        self.assertNotIn(SECRET_SENTINEL, Notification.objects.first().message)

    def test_unknown_fixture_rejected(self):
        self.auth(self.staff)
        response = self.sync({"fixture": "../../etc/passwd"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        with self.assertRaises(ServiceValidationError):
            load_fixture_payload("missing_fixture")
        self.assertEqual(len(FIXTURES), 3)


class Category13StaffOnlyPermissions(CISAKEVBase):
    """13. Staff permissions succeed."""

    def test_staff_can_use_all_step2_endpoints(self):
        self.auth(self.staff)
        self.assertEqual(self.client.get(VULNERABILITIES_URL).status_code, 200)
        self.assertEqual(self.preview().status_code, 200)
        self.assertEqual(self.sync().status_code, 200)
        vuln = Vulnerability.objects.first()
        self.assertEqual(
            self.client.get(f"{VULNERABILITIES_URL}{vuln.pk}/").status_code, 200
        )


class Category14AnonymousAccessRejection(CISAKEVBase):
    """14. Anonymous access rejection."""

    def test_anonymous_rejected_on_all_endpoints(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(VULNERABILITIES_URL).status_code, 403)
        self.assertEqual(self.client.get(f"{VULNERABILITIES_URL}1/").status_code, 403)
        self.assertEqual(self.preview().status_code, 403)
        self.assertEqual(self.sync().status_code, 403)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category15NonStaffAccessRejection(CISAKEVBase):
    """15. Non-staff access rejection."""

    def test_non_staff_rejected_on_all_endpoints(self):
        self.auth(self.non_staff)
        self.assertEqual(self.client.get(VULNERABILITIES_URL).status_code, 403)
        self.assertEqual(self.client.get(f"{VULNERABILITIES_URL}1/").status_code, 403)
        self.assertEqual(self.preview().status_code, 403)
        self.assertEqual(self.sync().status_code, 403)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category16DisabledFeedAndAntiForgery(CISAKEVBase):
    """16. Disabled feed rejection and request anti-forgery."""

    def test_disabled_source_rejects_sync_but_allows_preview(self):
        self.source.enabled = False
        self.source.save(update_fields=["enabled"])
        self.auth(self.staff)
        preview = self.preview()
        self.assertEqual(preview.status_code, 200)
        self.assertFalse(preview.json()["source_enabled"])
        response = self.sync()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(Vulnerability.objects.count(), 0)

    def test_client_cannot_forge_status_counters_or_secrets(self):
        self.auth(self.staff)
        forged = {
            "status": "success",
            "records_created": 999,
            "records_failed": 0,
            "error_summary": "clean",
            "raw_metadata": {"api_key": SECRET_SENTINEL},
            "triggered_by": self.non_staff.pk,
        }
        self.assertEqual(self.preview(forged).status_code, 400)
        self.assertEqual(self.sync(forged).status_code, 400)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(Vulnerability.objects.count(), 0)

    def test_pending_run_must_belong_to_source_and_be_pending(self):
        self.auth(self.staff)
        other_source = FeedSource.objects.get(slug="urlhaus")
        other_run = FeedSyncRun.objects.create(
            feed_source=other_source, status=FeedSyncRunStatus.PENDING
        )
        self.assertEqual(
            self.sync({"pending_run_id": other_run.pk}).status_code, 400
        )
        existing = self.sync().json()["run"]
        self.assertEqual(self.sync({"pending_run_id": existing["id"]}).status_code, 400)
        self.assertEqual(FeedSyncRun.objects.count(), 2)


class Category17DemoIndicatorsUnchanged(CISAKEVBase):
    """17. Existing demo Indicator records unchanged."""

    def test_demo_indicators_untouched_by_fixture_ingestion(self):
        indicator, _ = self.make_demo_records()
        before = list(
            Indicator.objects.values(
                "id", "value", "indicator_type", "confidence_level", "description"
            )
        )
        self.auth(self.staff)
        self.sync()
        self.sync()
        self.assertEqual(
            list(
                Indicator.objects.values(
                    "id", "value", "indicator_type", "confidence_level", "description"
                )
            ),
            before,
        )
        self.assertFalse(Indicator.objects.filter(value__startswith="CVE-").exists())
        self.assertEqual(Indicator.objects.get(pk=indicator.pk).value, "evil-fixture.example")


class Category18EvidenceClassificationUnchanged(CISAKEVBase):
    """18. Existing Evidence classification unchanged."""

    def test_evidence_classifications_remain_simulated(self):
        _, evidence = self.make_demo_records()
        before = list(
            Evidence.objects.values("id", "title", "source_name", "data_classification")
        )
        self.auth(self.staff)
        self.sync()
        self.sync()
        after = list(
            Evidence.objects.values("id", "title", "source_name", "data_classification")
        )
        self.assertEqual(after, before)
        self.assertTrue(
            all(row["data_classification"] == "simulated" for row in after)
        )
        self.assertEqual(Evidence.objects.get(pk=evidence.pk).data_classification, "simulated")
        self.assertTrue(Vulnerability.objects.exists())
        self.assertEqual(
            set(Vulnerability.objects.values_list("data_classification", flat=True)),
            {"simulated"},
        )


class Category19RiskScoringRemainsValid(CISAKEVBase):
    """19. Existing risk scoring tests remain valid after CVE ingestion."""

    def test_risk_scoring_api_and_similarity_still_work(self):
        indicator, evidence = self.make_demo_records()
        self.auth(self.staff)
        self.sync()
        response = self.client.post(
            "/api/analysis/risk-scores/calculate/",
            {"entity_type": "indicator", "entity_id": indicator.pk},
            format="json",
        )
        self.assertIn(response.status_code, (200, 201))
        self.assertIn("overall_score", response.json())
        self.assertEqual(
            self.client.get("/api/analysis/risk-scores/").status_code, 200
        )
        similarity = self.client.get(
            "/api/analysis/similarities/",
            {"entity_type": "indicator", "id": indicator.pk},
        )
        self.assertEqual(similarity.status_code, 200)
        self.assertEqual(evidence.data_classification, "simulated")


class Category20ReportsGraphTimelineFunctional(CISAKEVBase):
    """20. Existing reports, graph and timeline remain functional."""

    def test_report_graph_and_timeline_apis_and_builders(self):
        self.make_demo_records()
        self.auth(self.staff)
        self.sync()

        graph = self.client.get("/api/relationships/graph/")
        self.assertEqual(graph.status_code, 200)
        timeline = self.client.get("/api/intelligence/timeline/")
        self.assertEqual(timeline.status_code, 200)
        reports = self.client.get("/api/reports/")
        self.assertEqual(reports.status_code, 200)

        graph_data = build_graph()
        timeline_data = build_timeline()
        report_data = build_report_data(user=self.staff)
        self.assertIn("nodes", graph_data)
        self.assertIn("results", timeline_data)
        self.assertIn("disclaimer", report_data)
        serialized = json.dumps(
            {"graph": graph_data, "timeline": timeline_data, "report": report_data},
            default=str,
        )
        self.assertNotIn("CVE-2099-9001", serialized)
        self.assertNotIn("FixtureWidget", serialized)
