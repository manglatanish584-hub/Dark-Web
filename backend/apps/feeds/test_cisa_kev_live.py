"""Automated tests for Phase 2 Step 3 (25 required categories).

Every HTTP response is mocked in memory. No test contacts the real CISA
website or any external host.
"""

import json
from io import StringIO
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.analysis.risk import compute_risk_assessment
from apps.common import DataClassification
from apps.intelligence.models import Evidence, Indicator, IndicatorType
from apps.intelligence.timeline import build_timeline
from apps.notifications.models import Notification, NotificationType
from apps.relationships.graph import build_graph
from apps.relationships.models import Relationship
from apps.reports.builder import build_report_data

from .connectors.base import ConnectorFetchError, ConnectorValidationError
from .connectors.cisa_kev import (
    CISAKEVConnector,
    FIXTURE_CATALOG_URL,
    FIXTURE_SOURCE_NAME,
    LIVE_CATALOG_URL,
    OFFICIAL_CISA_KEV_JSON_URL,
)
from .models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    FeedSource,
    FeedSyncRun,
    FeedSyncRunMode,
    FeedSyncRunStatus,
    RansomwareCampaignUse,
    VULNERABILITY_DISCLAIMER,
    Vulnerability,
)
SECRET_SENTINEL = "SUPER_SECRET_SENTINEL_TOKEN_987654321!"
RUNS_URL = "/api/feeds/sync-runs/"


class FakeResponse:
    def __init__(self, body=b"", status=200, headers=None):
        if not isinstance(body, (bytes, bytearray)):
            body = body.encode("utf-8")
        self.body = bytes(body)
        self.status = status
        self.headers = headers if headers is not None else {"Content-Type": "application/json"}
        self.closed = False

    def read(self, amount=None):
        if amount is None:
            return self.body
        return self.body[:amount]

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True


class FakeOpener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def open(self, request, timeout=None):
        self.calls.append({"url": request.full_url, "headers": dict(request.headers), "timeout": timeout})
        result = self.responses.pop(0) if self.responses else FakeResponse(b"{}")
        if isinstance(result, Exception):
            raise result
        if result.status >= 400:
            raise HTTPError(
                request.full_url,
                result.status,
                "Mocked HTTP error",
                result.headers,
                BytesIO(result.body),
            )
        return result


class LiveCISAKEVBase(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self.staff = User.objects.create_user(
            username="live_staff", password="pass12345", is_staff=True
        )
        self.non_staff = User.objects.create_user(
            username="live_analyst", password="pass12345", is_staff=False
        )
        self.client = APIClient(HTTP_HOST="localhost")
        call_command("seed_feed_sources", stdout=StringIO())
        self.source = FeedSource.objects.get(slug="cisa-kev")
        self.source.enabled = True
        self.source.save(update_fields=["enabled"])

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def preview_url(self, slug="cisa-kev"):
        return f"/api/feeds/sources/{slug}/preview/"

    def sync_url(self, slug="cisa-kev"):
        return f"/api/feeds/sources/{slug}/sync/"

    @staticmethod
    def catalog(cves=None, *, version="2026-12-28", released="2026-12-28"):
        if cves is None:
            cves = ["CVE-2097-1001", "CVE-2097-1002"]
        entries = []
        for index, cve_id in enumerate(cves, start=1):
            entries.append(
                {
                    "cveID": cve_id,
                    "vendorProject": f"Mock Vendor {index}",
                    "product": f"Mock Product {index}",
                    "vulnerabilityName": f"Mock Product {index} Test Issue",
                    "dateAdded": "2026-01-15",
                    "shortDescription": f"Mocked test description for {cve_id}.",
                    "requiredAction": "Apply vendor updates per mocked catalog.",
                    "dueDate": "2026-02-01",
                    "knownRansomwareCampaignUse": ("Known", "Not Known", "Unknown")[index % 3],
                    "forensicTriage": "Mocked triage note.",
                    "notes": "Mocked public catalog test entry.",
                    "cwes": [79, 89],
                }
            )
        return {
            "title": "MOCKED CISA KEV CATALOG - TEST DATA ONLY",
            "catalogVersion": version,
            "dateReleased": released,
            "count": len(entries),
            "vulnerabilities": entries,
        }

    @staticmethod
    def json_response(payload, status=200, headers=None):
        body = json.dumps(payload).encode("utf-8") if not isinstance(payload, (bytes, str)) else payload
        return FakeResponse(body, status=status, headers=headers)

    def mock_catalog(self, *responses):
        opener = FakeOpener(*responses)
        patcher = patch(
            "apps.feeds.connectors.cisa_kev.urllib.request.build_opener",
            return_value=opener,
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        sleep_patcher = patch("apps.feeds.connectors.cisa_kev.time.sleep")
        sleep_patcher.start()
        self.addCleanup(sleep_patcher.stop)
        return opener

    def live_preview(self, payload=None, slug="cisa-kev"):
        return self.client.post(
            self.preview_url(slug), data={"mode": "live", **(payload or {})}, format="json"
        )

    def live_sync(self, payload=None, slug="cisa-kev"):
        return self.client.post(
            self.sync_url(slug), data={"mode": "live", **(payload or {})}, format="json"
        )

    def make_demo_records(self):
        indicator = Indicator(
            value="mock-demo.example",
            indicator_type=IndicatorType.DOMAIN,
            description="Simulated demo indicator.",
            confidence_level="high",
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


class Category01SuccessfulMockedHTTPResponse(LiveCISAKEVBase):
    """1. Successful mocked HTTP response using the official URL only."""

    def test_live_fetch_uses_official_url_headers_timeout_and_retrieved_at(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        connector = CISAKEVConnector(live=True, http_timeout=7.5)
        result = connector.parse(connector.fetch())
        self.assertEqual(len(opener.calls), 1)
        self.assertEqual(opener.calls[0]["url"], OFFICIAL_CISA_KEV_JSON_URL)
        self.assertEqual(opener.calls[0]["headers"]["Accept"], "application/json")
        self.assertEqual(opener.calls[0]["timeout"], 7.5)
        self.assertEqual(result.mode, "live")
        self.assertFalse(result.fixture)
        self.assertEqual(result.http_status, 200)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.source_url, OFFICIAL_CISA_KEV_JSON_URL)
        self.assertTrue(result.retrieved_at)
        self.assertEqual(len(result.records), 2)
        self.assertEqual(len(result.errors), 0)

    def test_live_mode_is_explicit_and_redirects_are_refused(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=False).fetch()
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True, live=True).fetch()
        with self.assertRaises(ConnectorValidationError):
            CISAKEVConnector(fixture=True).fetch()
        self.assertEqual(len(opener.calls), 0)


class Category02ValidCISACatalogParsing(LiveCISAKEVBase):
    """2. Valid CISA catalog parsing and field mapping."""

    def test_live_schema_fields(self):
        self.mock_catalog(self.json_response(self.catalog(["cve-2097-1001"])))
        result = CISAKEVConnector(live=True).parse(CISAKEVConnector(live=True).fetch())
        self.assertEqual(result.catalog_version, "2026-12-28")
        self.assertEqual(result.date_released, "2026-12-28")
        self.assertEqual(result.declared_count, 1)
        self.assertEqual(result.total_source_records, 1)
        record = result.records[0]
        self.assertEqual(record.external_id, "CVE-2097-1001")
        self.assertEqual(record.external_type, "cve")
        self.assertEqual(record.data_classification, DataClassification.PUBLIC)
        self.assertEqual(record.fields["source"], "CISA KEV")
        self.assertEqual(record.fields["vendor_project"], "Mock Vendor 1")
        self.assertEqual(record.fields["product"], "Mock Product 1")
        self.assertEqual(record.fields["vulnerability_description"], "Mocked test description for cve-2097-1001.")
        self.assertEqual(record.fields["required_action"], "Apply vendor updates per mocked catalog.")
        self.assertEqual(record.fields["known_ransomware_campaign_use"], RansomwareCampaignUse.NO)
        self.assertEqual(record.raw_metadata["cwes"], [79, 89])
        self.assertEqual(record.raw_metadata["forensicTriage"], "Mocked triage note.")
        self.assertNotIn("fixture", record.raw_metadata)
        self.assertEqual(record.provenance_url, f"{LIVE_CATALOG_URL}#CVE-2097-1001")

    def test_live_iso_datetime_released_and_string_cwes(self):
        payload = self.catalog(["CVE-2097-1001"])
        payload["catalogVersion"] = "2026.12.23"
        payload["dateReleased"] = "2026-12-23T17:48:01.4745Z"
        payload["vulnerabilities"][0]["cwes"] = "['CWE-89', 'CWE-79']"
        payload["vulnerabilities"][0]["forensicTriage"] = "Yes"
        connector = CISAKEVConnector(live=True)
        result = connector.parse(payload)
        self.assertEqual(result.catalog_version, "2026.12.23")
        self.assertEqual(result.date_released, "2026-12-23")
        self.assertEqual(result.records[0].raw_metadata["cwes"], ["CWE-89", "CWE-79"])
        self.assertEqual(result.records[0].raw_metadata["forensicTriage"], "Yes")


class Category03InvalidJSON(LiveCISAKEVBase):
    """3. Invalid JSON handling."""

    def test_invalid_json_preview_and_sync_do_not_write(self):
        self.mock_catalog(FakeResponse(b"<html>not json</html>"), FakeResponse(b"{broken json"))
        self.auth(self.staff)
        preview = self.live_preview()
        self.assertEqual(preview.status_code, 400)
        self.assertFalse(preview.json()["valid"])
        self.assertEqual(preview.json()["errors"][0], "Upstream response is not valid UTF-8 JSON.")
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

        sync = self.live_sync().json()["run"]
        self.assertEqual(sync["status"], FeedSyncRunStatus.FAILED)
        self.assertIn("not valid UTF-8 JSON", sync["error_summary"])
        self.assertEqual(Vulnerability.objects.count(), 0)

    def test_invalid_utf8_is_rejected(self):
        self.mock_catalog(FakeResponse(b"\xff\xfe\x00bad"))
        with self.assertRaises(ConnectorFetchError) as ctx:
            CISAKEVConnector(live=True).fetch()
        self.assertEqual(ctx.exception.reason, "invalid_json")


class Category04InvalidSchema(LiveCISAKEVBase):
    """4. Document-level CISA schema validation."""

    def test_schema_failures_rejected_without_writes(self):
        for bad in (
            ["not", "an", "object"],
            {"catalogVersion": "2026-12-28", "dateReleased": "2026-12-28"},
            {"catalogVersion": "", "dateReleased": "2026-12-28", "count": 0, "vulnerabilities": []},
            {"catalogVersion": "2026-12-28", "dateReleased": "bad-date", "count": 0, "vulnerabilities": []},
            {"catalogVersion": "2026-12-28", "dateReleased": "2026-12-28", "count": 99, "vulnerabilities": []},
        ):
            with self.subTest(bad=str(bad)[:60]):
                with self.assertRaises(ConnectorValidationError):
                    CISAKEVConnector(live=True).parse(bad)
        self.auth(self.staff)
        self.mock_catalog(self.json_response({"catalogVersion": "x", "vulnerabilities": {}}))
        self.assertEqual(self.live_preview().status_code, 400)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category05HTTP4xxAnd5xx(LiveCISAKEVBase):
    """5. HTTP 4xx and 5xx error handling."""

    def test_4xx_not_retried_and_5xx_bounded(self):
        self.mock_catalog(
            FakeResponse(b"forbidden", status=403),
            FakeResponse(b"down", status=500),
            FakeResponse(b"down", status=503),
            FakeResponse(b"down", status=500),
        )
        with self.assertRaises(ConnectorFetchError) as ctx403:
            CISAKEVConnector(live=True, max_retries=2).fetch()
        self.assertEqual(ctx403.exception.reason, "http_error")
        self.assertIn("HTTP 403", str(ctx403.exception))

        with self.assertRaises(ConnectorFetchError) as ctx500:
            CISAKEVConnector(live=True, max_retries=2).fetch()
        self.assertEqual(ctx500.exception.reason, "http_error")
        self.assertIn("HTTP 500", str(ctx500.exception))


class Category06Timeout(LiveCISAKEVBase):
    """6. Connection/read timeout handling."""

    def test_timeout_produces_sanitized_fetch_error(self):
        self.mock_catalog(
            URLError(TimeoutError("timed out")),
            URLError(TimeoutError("timed out")),
            URLError(TimeoutError("timed out")),
        )
        connector = CISAKEVConnector(live=True, max_retries=2, backoff_seconds=0)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "timeout")
        self.assertEqual(connector.attempts, 3)
        self.assertNotIn(OFFICIAL_CISA_KEV_JSON_URL, str(ctx.exception))


class Category07BoundedRetryBehavior(LiveCISAKEVBase):
    """7. Bounded retries and backoff for 429/5xx."""

    def test_429_retry_after_succeeds(self):
        opener = self.mock_catalog(
            FakeResponse(b"slow down", status=429, headers={"Retry-After": "2"}),
            self.json_response(self.catalog()),
        )
        with patch("apps.feeds.connectors.cisa_kev.time.sleep") as sleep:
            connector = CISAKEVConnector(live=True, max_retries=2, backoff_seconds=0.5)
            result = connector.parse(connector.fetch())
        self.assertEqual(connector.attempts, 2)
        sleep.assert_called_once_with(2.0)
        self.assertEqual(len(result.records), 2)

    def test_retries_never_exceed_max(self):
        self.mock_catalog(*[FakeResponse(b"busy", status=429)] * 10)
        connector = CISAKEVConnector(live=True, max_retries=2, backoff_seconds=0)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "rate_limited")
        self.assertEqual(connector.attempts, 3)


class Category08OversizedResponseRejection(LiveCISAKEVBase):
    """8. Response size limits."""

    def test_content_length_and_stream_size_rejected(self):
        self.mock_catalog(
            FakeResponse(b"{}", headers={"Content-Length": "99999999"}),
            FakeResponse(b"x" * 70000),
        )
        with self.assertRaises(ConnectorFetchError) as ctx_len:
            CISAKEVConnector(live=True, max_bytes=65536).fetch()
        self.assertEqual(ctx_len.exception.reason, "oversized_response")

        with self.assertRaises(ConnectorFetchError) as ctx_body:
            CISAKEVConnector(live=True, max_bytes=65536).fetch()
        self.assertEqual(ctx_body.exception.reason, "oversized_response")


class Category09MissingAndMalformedFields(LiveCISAKEVBase):
    """9. Missing and malformed fields are isolated safely."""

    def test_malformed_entries_isolated(self):
        payload = self.catalog(["CVE-2097-1001"])

        def broken_entry():
            return {
                "cveID": "CVE-2097-1002",
                "vendorProject": 12345,
                "dateAdded": "not-a-date",
                "knownRansomwareCampaignUse": "Maybe",
            }

        payload["vulnerabilities"].extend(
            [broken_entry(), "not-an-object", {"vendorProject": "Missing CVE"}]
        )
        payload["count"] = len(payload["vulnerabilities"])
        self.mock_catalog(self.json_response(payload))
        self.auth(self.staff)
        sync = self.live_sync().json()["run"]
        self.assertEqual(sync["status"], FeedSyncRunStatus.PARTIAL)
        self.assertEqual(sync["records_fetched"], 1)
        self.assertEqual(sync["records_created"], 1)
        self.assertEqual(sync["records_failed"], 3)
        self.assertEqual(Vulnerability.objects.count(), 1)


class Category10InvalidCVEIdentifiers(LiveCISAKEVBase):
    """10. Invalid CVE identifiers rejected per record."""

    def test_invalid_cves_isolated(self):
        payload = self.catalog(["CVE-2097-1001", "NOT-A-CVE", "CVE-2024-00001", "", None])
        self.mock_catalog(self.json_response(payload))
        result = CISAKEVConnector(live=True).parse(payload)
        self.assertEqual(len(result.records), 1)
        self.assertEqual(len(result.errors), 4)
        self.auth(self.staff)
        run = self.live_sync().json()["run"]
        self.assertEqual(run["records_created"], 1)
        self.assertEqual(run["records_failed"], 4)


class Category11DuplicateCVEHandling(LiveCISAKEVBase):
    """11. Duplicate CVE handling in payload and across syncs."""

    def test_document_duplicates_and_second_sync_idempotent(self):
        payload = self.catalog(["CVE-2097-1001", "cve-2097-1001", "CVE-2097-1002"])
        self.mock_catalog(
            self.json_response(payload),
            self.json_response(payload),
        )
        self.auth(self.staff)
        first = self.live_sync().json()["run"]
        second = self.live_sync().json()["run"]
        self.assertEqual((first["records_created"], first["records_skipped"]), (2, 1))
        self.assertEqual((second["records_created"], second["records_updated"]), (0, 0))
        self.assertEqual(Vulnerability.objects.count(), 2)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 2)


class Category12ExistingRecordUpdates(LiveCISAKEVBase):
    """12. Safe updates to existing Vulnerability records."""

    def test_only_importable_fields_updated(self):
        first = self.catalog(["CVE-2097-1001"])
        self.mock_catalog(
            self.json_response(first),
            self.json_response(first),
        )
        self.auth(self.staff)
        self.live_sync()
        vuln = Vulnerability.objects.get(cve_id="CVE-2097-1001")
        original_imported_at = vuln.imported_at
        original_first_seen = vuln.source_first_seen
        original_classification = vuln.data_classification

        updated = self.catalog(["CVE-2097-1001"], version="2026-12-29", released="2026-12-29")
        updated["vulnerabilities"][0]["shortDescription"] = "Updated mocked description."
        updated["vulnerabilities"][0]["cwes"] = [79]
        opener = self.mock_catalog(self.json_response(updated))
        run = self.live_sync().json()["run"]
        self.assertEqual(len(opener.calls), 1)
        self.assertEqual((run["records_updated"], run["records_created"]), (1, 0))
        vuln.refresh_from_db()
        self.assertEqual(vuln.vulnerability_description, "Updated mocked description.")
        self.assertEqual(vuln.raw_metadata["cwes"], [79])
        self.assertGreater(vuln.source_last_seen, original_first_seen)
        self.assertEqual(vuln.imported_at, original_imported_at)
        self.assertEqual(vuln.source_first_seen, original_first_seen)
        self.assertEqual(vuln.data_classification, original_classification)


class Category13AnalystEnteredFieldsPreservation(LiveCISAKEVBase):
    """13. Analyst-owned fields and metadata are never overwritten."""

    def test_analyst_metadata_and_source_first_seen_preserved(self):
        vuln = Vulnerability.objects.create(
            cve_id="CVE-2097-1001",
            source="CISA KEV (test fixture)",
            data_classification=DataClassification.SIMULATED,
            source_reference_url=f"{FIXTURE_CATALOG_URL}/CVE-2097-1001",
            raw_metadata={"fixture": True, "analyst_note": "Analyst-owned"},
        )
        self.mock_catalog(self.json_response(self.catalog(["CVE-2097-1001"])))
        self.auth(self.staff)
        run = self.live_sync().json()["run"]
        self.assertEqual(run["records_skipped"], 1)
        self.assertEqual((run["records_created"], run["records_updated"]), (0, 0))
        vuln.refresh_from_db()
        self.assertEqual(vuln.source, FIXTURE_SOURCE_NAME)
        self.assertEqual(vuln.data_classification, DataClassification.SIMULATED)
        self.assertEqual(vuln.raw_metadata["analyst_note"], "Analyst-owned")
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)

    def test_existing_public_record_keeps_analyst_metadata_keys(self):
        Vulnerability.objects.create(
            cve_id="CVE-2097-1001",
            raw_metadata={"analyst_note": "Keep me", "cwes": [20]},
            source_first_seen=None,
        )
        self.mock_catalog(self.json_response(self.catalog(["CVE-2097-1001"])))
        self.auth(self.staff)
        self.assertEqual(self.live_sync().json()["run"]["records_updated"], 1)
        vuln = Vulnerability.objects.get(cve_id="CVE-2097-1001")
        self.assertEqual(vuln.raw_metadata["analyst_note"], "Keep me")
        self.assertEqual(vuln.raw_metadata["cwes"], [79, 89])
        self.assertIsNone(vuln.source_first_seen)


class Category14ProvenanceCreation(LiveCISAKEVBase):
    """14. ExternalIndicatorRef provenance creation and API visibility."""

    def test_provenance_ref_and_public_classification(self):
        self.mock_catalog(self.json_response(self.catalog(["CVE-2097-1001"])))
        self.auth(self.staff)
        self.assertEqual(self.live_sync().status_code, 200)
        ref = ExternalIndicatorRef.objects.get(feed_source=self.source, external_id="CVE-2097-1001")
        self.assertEqual(ref.external_type, ExternalIndicatorType.CVE)
        self.assertEqual(ref.vulnerability.cve_id, "CVE-2097-1001")
        self.assertIsNone(ref.indicator)
        self.assertEqual(ref.provenance_url, f"{LIVE_CATALOG_URL}#CVE-2097-1001")
        self.assertIsNotNone(ref.source_first_seen)
        self.assertIsNotNone(ref.source_last_seen)

        external = self.client.get("/api/feeds/external-indicators/", {"external_id": "CVE-2097-1001"})
        self.assertEqual(external.status_code, 200)
        row = external.json()["results"][0]
        self.assertEqual(row["data_classification"], "public")
        self.assertEqual(row["vulnerability_cve_id"], "CVE-2097-1001")
        detail = self.client.get("/api/vulnerabilities/")
        self.assertEqual(detail.json()["results"][0]["data_classification"], "public")
        self.assertEqual(detail.json()["results"][0]["disclaimer"], VULNERABILITY_DISCLAIMER)

    def test_indicator_linked_provenance_ref_never_overwritten(self):
        indicator, _ = self.make_demo_records()
        vuln = Vulnerability.objects.create(cve_id="CVE-2097-1001")
        ExternalIndicatorRef.objects.create(
            feed_source=self.source,
            external_id="CVE-2097-1001",
            external_type=ExternalIndicatorType.DOMAIN,
            indicator=indicator,
        )
        self.mock_catalog(self.json_response(self.catalog(["CVE-2097-1001"])))
        self.auth(self.staff)
        run = self.live_sync().json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED, run)
        self.assertEqual((run["records_created"], run["records_updated"], run["records_failed"]), (0, 0, 1))
        self.assertIn("linked to an Indicator", run["error_summary"])
        ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source, external_id="CVE-2097-1001"
        )
        self.assertEqual(ref.indicator_id, indicator.pk)


class Category15PreviewZeroDatabaseWrites(LiveCISAKEVBase):
    """15. Live preview reports required counts and performs zero writes."""

    def test_live_preview_fields_and_zero_writes(self):
        payload = self.catalog(["CVE-2097-1001", "cve-2097-1001", "BAD-CVE"])
        self.mock_catalog(self.json_response(payload))
        self.auth(self.staff)
        response = self.live_preview()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["mode"], "live")
        self.assertTrue(data["live"])
        self.assertFalse(data["no_external_api_called"])
        self.assertTrue(data["valid"])
        self.assertEqual(data["source"], "cisa-kev")
        self.assertEqual(data["source_url"], OFFICIAL_CISA_KEV_JSON_URL)
        self.assertTrue(data["retrieved_at"])
        self.assertEqual(data["catalog_version"], "2026-12-28")
        self.assertEqual(data["date_released"], "2026-12-28")
        self.assertEqual(data["disclaimer"], VULNERABILITY_DISCLAIMER)
        summary = data["summary"]
        self.assertEqual(summary["total_source_records"], 3)
        self.assertEqual(summary["valid_records"], 1)
        self.assertEqual(summary["invalid_records"], 1)
        self.assertEqual(summary["new_cves"], 1)
        self.assertEqual(summary["existing_cves"], 0)
        self.assertEqual(summary["records_requiring_updates"], 0)
        self.assertEqual(summary["skipped_records"], 1)
        self.assertEqual(Vulnerability.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

    def test_live_preview_detects_existing_and_updates(self):
        self.mock_catalog(
            self.json_response(self.catalog(["CVE-2097-1001"])),
            self.json_response(self.catalog(["CVE-2097-1001"], released="2026-12-29")),
            self.json_response(self.catalog(["CVE-2097-1001"], released="2026-12-29")),
        )
        self.auth(self.staff)
        self.live_sync()
        preview = self.live_preview().json()
        self.assertEqual(preview["summary"]["existing_cves"], 1)
        self.assertEqual(preview["summary"]["records_requiring_updates"], 1)
        self.assertEqual(len(preview["to_update"]), 1)
        self.assertEqual(FeedSyncRun.objects.count(), 1)


class Category16AccurateFeedSyncRunCounters(LiveCISAKEVBase):
    """16. Accurate FeedSyncRun counters and metadata for live runs."""

    def test_counters_status_mode_and_timestamps(self):
        payload = self.catalog(["CVE-2097-1001", "CVE-2097-1002", "BAD-ID", "cve-2097-1001"])
        self.mock_catalog(self.json_response(payload))
        self.auth(self.staff)
        response = self.live_sync()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["mode"], "live")
        self.assertFalse(body["no_external_api_called"])
        self.assertEqual(body["source_url"], OFFICIAL_CISA_KEV_JSON_URL)
        run = FeedSyncRun.objects.get(pk=body["run"]["id"])
        self.assertEqual(run.mode, FeedSyncRunMode.LIVE)
        self.assertEqual(run.status, FeedSyncRunStatus.PARTIAL)
        self.assertEqual(run.triggered_by, self.staff)
        self.assertEqual((run.records_fetched, run.records_created, run.records_updated), (2, 2, 0))
        self.assertEqual((run.records_skipped, run.records_failed), (1, 1))
        self.assertIsNotNone(run.source_retrieved_at)
        self.assertIsNotNone(FeedSource.objects.get(slug="cisa-kev").last_synced_at)


class Category17FailedSyncHandling(LiveCISAKEVBase):
    """17. Failed live sync handling, sanitized errors, and notifications."""

    def test_http_failure_records_failed_run_and_notifies_staff(self):
        self.mock_catalog(*[FakeResponse(b"server error", status=503)] * 3)
        self.auth(self.staff)
        response = self.live_sync()
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertEqual(run["records_failed"], 1)
        self.assertIn("HTTP 503", run["error_summary"])
        self.assertIsNone(FeedSource.objects.get(slug="cisa-kev").last_synced_at)
        notifications = Notification.objects.filter(
            recipient=self.staff, alert_type=NotificationType.SYSTEM
        )
        self.assertEqual(notifications.count(), 1)
        self.assertIn("Live CISA KEV", notifications.first().message)

    def test_error_summary_redacts_secret_values(self):
        self.mock_catalog(
            FakeResponse(f"Auth-Key: {SECRET_SENTINEL}".encode(), status=401)
        )
        self.auth(self.staff)
        run = self.live_sync().json()["run"]
        self.assertNotIn(SECRET_SENTINEL, run["error_summary"])
        self.assertNotIn(SECRET_SENTINEL, Notification.objects.first().message)

    def test_pending_run_transition_supported_in_live_mode(self):
        self.mock_catalog(self.json_response(self.catalog()))
        self.auth(self.staff)
        pending = self.client.post(RUNS_URL, {"source_slug": "cisa-kev"}, format="json").json()["run"]
        response = self.live_sync({"pending_run_id": pending["id"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["run"]["id"], pending["id"])
        self.assertEqual(response.json()["run"]["mode"], "live")
        self.assertEqual(response.json()["run"]["status"], FeedSyncRunStatus.SUCCESS)


class Category18AnonymousPermissionRejection(LiveCISAKEVBase):
    """18. Anonymous users rejected on live preview/sync before any HTTP call."""

    def test_anonymous_cannot_preview_or_sync_live(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        self.client.force_authenticate(user=None)
        self.assertEqual(self.live_preview().status_code, 403)
        self.assertEqual(self.live_sync().status_code, 403)
        self.assertEqual(len(opener.calls), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category19NonStaffPermissionRejection(LiveCISAKEVBase):
    """19. Non-staff users rejected on live preview/sync before any HTTP call."""

    def test_non_staff_cannot_preview_or_sync_live(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        self.auth(self.non_staff)
        self.assertEqual(self.live_preview().status_code, 403)
        self.assertEqual(self.live_sync().status_code, 403)
        self.assertEqual(len(opener.calls), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category20StaffAuthorization(LiveCISAKEVBase):
    """20. Staff authorization and anti-forgery controls."""

    def test_staff_can_preview_and_sync_live_but_cannot_forge_fields(self):
        opener = self.mock_catalog(
            self.json_response(self.catalog()),
            self.json_response(self.catalog()),
        )
        self.auth(self.staff)
        forged = {
            "mode": "live",
            "status": "success",
            "records_created": 999,
            "error_summary": "clean",
            "source_url": "https://evil.example/feed.json",
            "retrieved_at": "1999-01-01T00:00:00Z",
            "triggered_by": self.non_staff.pk,
            "provenance_url": "https://evil.example",
            "raw_metadata": {"api_key": SECRET_SENTINEL},
            "url": "https://evil.example/feed.json",
            "headers": {"Auth-Key": SECRET_SENTINEL},
        }
        self.assertEqual(self.client.post(self.preview_url(), forged, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.sync_url(), forged, format="json").status_code, 400)
        self.assertEqual(len(opener.calls), 0)
        self.assertEqual(self.live_preview().status_code, 200)
        self.assertEqual(self.live_sync().status_code, 200)
        self.assertEqual(len(opener.calls), 2)
        for call in opener.calls:
            self.assertEqual(call["url"], OFFICIAL_CISA_KEV_JSON_URL)
            self.assertNotIn(SECRET_SENTINEL, json.dumps(call["headers"]))

    def test_live_mode_rejects_fixture_and_other_sources(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        self.auth(self.staff)
        self.assertEqual(
            self.client.post(
                self.preview_url(), {"mode": "live", "fixture": "cisa_kev_test_fixture"}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                self.sync_url(), {"mode": "live", "fixture": "cisa_kev_test_fixture"}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(self.live_preview(slug="urlhaus").status_code, 400)
        self.assertEqual(self.live_sync(slug="urlhaus").status_code, 400)
        self.assertEqual(len(opener.calls), 0)


class Category21DisabledFeedRejection(LiveCISAKEVBase):
    """21. Disabled source rejection and server-side live kill switch."""

    def test_disabled_source_blocks_sync_without_http_call(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        self.source.enabled = False
        self.source.save(update_fields=["enabled"])
        self.auth(self.staff)
        self.assertEqual(self.live_preview().status_code, 200)
        self.assertEqual(self.live_sync().status_code, 400)
        self.assertEqual(len(opener.calls), 1)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

    @override_settings(FEED_LIVE_ENABLED=False)
    def test_server_side_kill_switch_blocks_live_fetch(self):
        opener = self.mock_catalog(self.json_response(self.catalog()))
        self.auth(self.staff)
        self.assertEqual(self.live_preview().status_code, 400)
        self.assertEqual(self.live_sync().status_code, 400)
        self.assertEqual(len(opener.calls), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)


class Category22FixtureModeStillWorks(LiveCISAKEVBase):
    """22. Fixture mode stays independent and makes no HTTP requests."""

    def test_fixture_preview_and_sync_unchanged(self):
        opener = self.mock_catalog()
        self.auth(self.staff)
        preview = self.client.post(self.preview_url(), {}, format="json")
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["mode"], "fixture")
        self.assertTrue(preview.json()["no_external_api_called"])
        self.assertEqual(preview.json()["summary"]["records_created"], 3)
        self.assertEqual(Vulnerability.objects.count(), 0)

        first = self.client.post(self.sync_url(), {}, format="json").json()["run"]
        second = self.client.post(self.sync_url(), {}, format="json").json()["run"]
        self.assertEqual((first["status"], first["records_created"]), ("success", 3))
        self.assertEqual((second["status"], second["records_created"]), ("success", 0))
        self.assertEqual(first["mode"], "fixture")
        self.assertTrue(Vulnerability.objects.filter(data_classification="simulated").exists())
        self.assertEqual(len(opener.calls), 0)

    def test_classification_conflict_skips_fixture_row_during_live_sync(self):
        self.mock_catalog(self.json_response(self.catalog(["CVE-2099-9001"])))
        self.auth(self.staff)
        self.client.post(self.sync_url(), {}, format="json")
        self.assertEqual(Vulnerability.objects.get(cve_id="CVE-2099-9001").data_classification, "simulated")
        run = self.live_sync().json()["run"]
        self.assertEqual((run["records_created"], run["records_updated"], run["records_skipped"]), (0, 0, 1))
        self.assertEqual(Vulnerability.objects.get(cve_id="CVE-2099-9001").source, FIXTURE_SOURCE_NAME)


class Category23Step1TestsPass(LiveCISAKEVBase):
    """23. Step 1 pending-only API behavior remains backward compatible."""

    def test_pending_run_api_unchanged(self):
        self.mock_catalog()
        self.auth(self.staff)
        response = self.client.post(RUNS_URL, {"source_slug": "cisa-kev"}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertFalse(response.json()["execution_implemented"])
        self.assertEqual(response.json()["run"]["status"], FeedSyncRunStatus.PENDING)
        self.assertEqual(
            self.client.post(
                RUNS_URL, {"source_slug": "cisa-kev", "status": "success"}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(Vulnerability.objects.count(), 0)


class Category24Step2TestsPass(LiveCISAKEVBase):
    """24. Step 2 fixture model/provenance/API behavior remains intact."""

    def test_step2_endpoints_and_read_serializers(self):
        opener = self.mock_catalog()
        self.auth(self.staff)
        self.assertEqual(self.client.post(self.sync_url(), {}, format="json").status_code, 200)
        vuln = Vulnerability.objects.get(cve_id="CVE-2099-9001")
        detail = self.client.get(f"/api/vulnerabilities/{vuln.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["disclaimer"], VULNERABILITY_DISCLAIMER)
        self.assertEqual(detail.json()["data_classification"], "simulated")
        self.assertEqual(len(detail.json()["provenance"]), 1)
        self.assertEqual(
            self.client.get("/api/vulnerabilities/", {"cve_id": "CVE-2099-9001"}).json()["count"], 1
        )
        self.assertEqual(len(opener.calls), 0)


class Category25RiskScoringBehaviorUnchanged(LiveCISAKEVBase):
    """25. Risk scoring, similarity, graph, timeline, and reports unchanged."""

    def test_live_sync_does_not_affect_existing_analysis_engines(self):
        indicator, evidence = self.make_demo_records()
        before = compute_risk_assessment("indicator", indicator)
        self.mock_catalog(self.json_response(self.catalog()))
        self.auth(self.staff)
        self.assertEqual(self.live_sync().status_code, 200)
        after = compute_risk_assessment("indicator", indicator)

        self.assertEqual(before["overall_score"], after["overall_score"])
        self.assertEqual(before["factors"], after["factors"])
        self.assertEqual(before["disclaimer"], after["disclaimer"])
        self.assertEqual(Indicator.objects.count(), 1)
        self.assertEqual(Evidence.objects.count(), 1)
        self.assertEqual(Evidence.objects.get(pk=evidence.pk).data_classification, "simulated")
        self.assertEqual(Relationship.objects.count(), 0)
        self.assertFalse(
            any("CVE-2097-1001" in str(blob) for blob in (
                build_graph(), build_timeline(), build_report_data(user=self.staff)
            ))
        )
        self.assertEqual(self.client.get("/api/analysis/risk-scores/").status_code, 200)
        self.assertEqual(self.client.get("/api/relationships/graph/").status_code, 200)
        self.assertEqual(self.client.get("/api/intelligence/timeline/").status_code, 200)
        self.assertEqual(self.client.get("/api/reports/").status_code, 200)


class FixtureCleanupCommandTests(LiveCISAKEVBase):
    """Task 5: narrowly scoped fixture cleanup with explicit confirmation."""

    def _create_fixture_rows(self):
        call_command("seed_feed_sources", stdout=StringIO())
        for suffix in ("9001", "9002", "9003"):
            cve_id = f"CVE-2099-{suffix}"
            vuln = Vulnerability.objects.create(
                cve_id=cve_id,
                source=FIXTURE_SOURCE_NAME,
                data_classification=DataClassification.SIMULATED,
                source_reference_url=f"{FIXTURE_CATALOG_URL}/{cve_id}",
                raw_metadata={"fixture": True},
            )
            ExternalIndicatorRef.objects.create(
                feed_source=self.source,
                external_id=cve_id,
                external_type=ExternalIndicatorType.CVE,
                vulnerability=vuln,
                provenance_url=f"{FIXTURE_CATALOG_URL}/{cve_id}",
                raw_metadata={"fixture": True},
            )

    def test_dry_run_deletes_nothing_and_confirm_deletes_only_fixture_rows(self):
        self._create_fixture_rows()
        indicator, evidence = self.make_demo_records()
        real_vuln = Vulnerability.objects.create(
            cve_id="CVE-2026-12345",
            source="CISA KEV",
            data_classification=DataClassification.PUBLIC,
        )
        ExternalIndicatorRef.objects.create(
            feed_source=self.source,
            external_id="CVE-2026-12345",
            external_type=ExternalIndicatorType.CVE,
            vulnerability=real_vuln,
            provenance_url=f"{LIVE_CATALOG_URL}#CVE-2026-12345",
        )
        out = StringIO()
        call_command("cleanup_cisa_kev_fixtures", stdout=out)
        self.assertIn("DRY RUN", out.getvalue())
        self.assertEqual(Vulnerability.objects.count(), 4)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 4)

        out = StringIO()
        call_command("cleanup_cisa_kev_fixtures", "--confirm", stdout=out)
        self.assertIn("deleted 3 Vulnerability row(s) and 3 ExternalIndicatorRef row(s)", out.getvalue())
        self.assertEqual(
            set(Vulnerability.objects.values_list("cve_id", flat=True)), {"CVE-2026-12345"}
        )
        self.assertEqual(ExternalIndicatorRef.objects.count(), 1)
        self.assertEqual(Indicator.objects.get(pk=indicator.pk).value, "mock-demo.example")
        self.assertEqual(Evidence.objects.get(pk=evidence.pk).data_classification, "simulated")
        self.assertEqual(FeedSource.objects.count(), 4)

    def test_aborts_when_ownership_cannot_be_established(self):
        self._create_fixture_rows()
        vuln = Vulnerability.objects.get(cve_id="CVE-2099-9002")
        vuln.data_classification = DataClassification.PUBLIC
        vuln.save(update_fields=["data_classification"])
        with self.assertRaises(Exception) as ctx:
            call_command("cleanup_cisa_kev_fixtures", "--confirm", stdout=StringIO())
        self.assertIn("deleting nothing", str(ctx.exception))
        self.assertEqual(Vulnerability.objects.count(), 3)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 3)
