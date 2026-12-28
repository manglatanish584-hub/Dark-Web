"""Automated tests for Phase 2 Step 4 (28 required categories).

Every HTTP response is mocked in memory. No test contacts the real URLhaus API
or any external host. Mocked live payloads use reserved `example.invalid`
domains so no real malware URL is ever stored, visited, or executed.
"""

import json
import os
from io import BytesIO, StringIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.analysis.models import RiskAssessment
from apps.analysis.risk import compute_risk_assessment
from apps.cases.models import InvestigationCase
from apps.intelligence.models import Evidence, Indicator, IndicatorType
from apps.intelligence.timeline import build_timeline
from apps.notifications.models import Notification
from apps.relationships.graph import build_graph
from apps.relationships.models import Relationship
from apps.reports.builder import build_report_data

from .connectors.base import ConnectorFetchError, ConnectorValidationError
from .connectors.urlhaus import (
    AUTH_KEY_ENV_VAR,
    DEFAULT_RECENT_LIMIT,
    FIXTURE_MARKER,
    MAX_RECENT_LIMIT,
    OFFICIAL_URLHAUS_RECENT_URL,
    URLHAUS_DISCLAIMER,
    URLhausConnector,
    normalize_url,
    _parse_utc_timestamp,
)
from .models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    FeedSource,
    FeedSyncRun,
    FeedSyncRunMode,
    FeedSyncRunStatus,
    Vulnerability,
)
from .services import (
    URLHAUS_FIXTURES,
    execute_fixture_sync,
    load_fixture_payload,
    preview_feed_sync,
)

FAKE_AUTH_KEY = "FAKE_TEST_AUTH_KEY_1234567890"
SECRET_SENTINEL = "SUPER_SECRET_SENTINEL_TOKEN_987654321!"
PREVIEW_URL = "/api/feeds/sources/urlhaus/preview/"
SYNC_URL = "/api/feeds/sources/urlhaus/sync/"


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
        self.calls.append(
            {
                "url": request.full_url,
                "headers": dict(request.headers),
                "timeout": timeout,
                "method": request.get_method(),
            }
        )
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


class URLhausBase(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self.staff = User.objects.create_user(
            username="urlhaus_staff", password="pass12345", is_staff=True
        )
        self.non_staff = User.objects.create_user(
            username="urlhaus_analyst", password="pass12345", is_staff=False
        )
        self.client = APIClient(HTTP_HOST="localhost")
        call_command("seed_feed_sources", stdout=StringIO())
        self.source = FeedSource.objects.get(slug="urlhaus")
        self.source.enabled = True
        self.source.save(update_fields=["enabled"])
        self.cisa_source = FeedSource.objects.get(slug="cisa-kev")

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def set_auth_key(self, key=FAKE_AUTH_KEY):
        patcher = patch.dict(os.environ, {AUTH_KEY_ENV_VAR: key})
        patcher.start()
        self.addCleanup(patcher.stop)

    def without_auth_key(self):
        patcher = patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(AUTH_KEY_ENV_VAR, None)

    def preview(self, payload=None, slug="urlhaus"):
        return self.client.post(
            f"/api/feeds/sources/{slug}/preview/",
            data=payload or {},
            format="json",
        )

    def sync(self, payload=None, slug="urlhaus"):
        return self.client.post(
            f"/api/feeds/sources/{slug}/sync/",
            data=payload or {},
            format="json",
        )

    @staticmethod
    def json_response(payload, status=200, headers=None):
        body = json.dumps(payload).encode("utf-8") if not isinstance(payload, (bytes, str)) else payload
        return FakeResponse(body, status=status, headers=headers)

    @staticmethod
    def live_payload(urls=None, query_status="ok"):
        if urls is None:
            urls = [
                {
                    "id": "900001",
                    "urlhaus_reference": "https://urlhaus.abuse.ch/url/900001/",
                    "url": "https://live-mock.example.invalid/path/fixture.bin",
                    "url_status": "offline",
                    "host": "live-mock.example.invalid",
                    "date_added": "2099-01-02 10:00:00 UTC",
                    "threat": "malware_download",
                    "blacklists": {"surbl": "not listed", "spamhaus_dbl": "not listed"},
                    "reporter": "do_not_store_reporter",
                    "larted": "true",
                    "tags": ["mock-fixture"],
                    "payloads": [{"response_sha256": "do_not_store"}],
                }
            ]
        return {"query_status": query_status, "urls": urls}

    def mock_live(self, *responses):
        opener = FakeOpener(*responses)
        patcher = patch(
            "apps.feeds.connectors.urlhaus.urllib.request.build_opener",
            return_value=opener,
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        sleep_patcher = patch("apps.feeds.connectors.urlhaus.time.sleep")
        sleep_mock = sleep_patcher.start()
        self.addCleanup(sleep_patcher.stop)
        return opener, sleep_mock

    def make_demo_records(self):
        indicator = Indicator.objects.create(
            indicator_type=IndicatorType.DOMAIN,
            value="demo-fixture.example",
            description="Fictional demo indicator.",
        )
        evidence = Evidence.objects.create(
            title="Fictional demo evidence",
            source_name="Simulated dataset",
            description="[TEST FIXTURE] Fictional evidence.",
            data_classification="simulated",
        )
        return indicator, evidence

    def make_cisa_baseline(self):
        """Import the local CISA fixture once so CISA/provenance rows exist."""
        call_command("seed_feed_sources", stdout=StringIO())
        cisa = FeedSource.objects.get(slug="cisa-kev")
        cisa.enabled = True
        cisa.save(update_fields=["enabled"])
        return execute_fixture_sync(cisa, triggered_by=self.staff)


class Category01ConnectorInitialization(URLhausBase):
    """1. URLhaus connector initialization."""

    def test_modes_limits_and_exact_official_url(self):
        fixture_connector = URLhausConnector(fixture=True)
        self.assertEqual(fixture_connector.source_slug, "urlhaus")
        self.assertEqual(fixture_connector.mode, "fixture")
        self.assertTrue(fixture_connector.fixture_mode)
        self.assertFalse(fixture_connector.live_mode)
        self.assertEqual(fixture_connector.request_limit, DEFAULT_RECENT_LIMIT)
        self.assertEqual(fixture_connector.source_url, "")

        live_connector = URLhausConnector(live=True)
        self.assertEqual(live_connector.mode, "live")
        self.assertEqual(live_connector.request_limit, DEFAULT_RECENT_LIMIT)
        self.assertEqual(
            live_connector.source_url,
            f"{OFFICIAL_URLHAUS_RECENT_URL}limit/{DEFAULT_RECENT_LIMIT}/",
        )

        capped = URLhausConnector(live=True, max_records=5000)
        self.assertEqual(capped.request_limit, MAX_RECENT_LIMIT)
        self.assertEqual(
            capped.source_url,
            f"{OFFICIAL_URLHAUS_RECENT_URL}limit/{MAX_RECENT_LIMIT}/",
        )

        parse_only = URLhausConnector()
        self.assertEqual(parse_only.mode, "parse_only")
        with self.assertRaises(ConnectorValidationError):
            parse_only.fetch()
        with self.assertRaises(ConnectorValidationError):
            URLhausConnector(fixture=True, live=True)


class Category02MissingApiKey(URLhausBase):
    """2. Missing API key produces a clear sanitized configuration error."""

    def test_connector_missing_key_error(self):
        self.without_auth_key()
        connector = URLhausConnector(live=True)
        self.assertFalse(connector.auth_key_configured)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "missing_auth_key")
        self.assertIn(AUTH_KEY_ENV_VAR, str(ctx.exception))
        self.assertNotIn("Auth-Key:", str(ctx.exception))

    def test_missing_key_preview_and_sync_do_not_contact_api(self):
        self.without_auth_key()
        opener, _ = self.mock_live(self.json_response(self.live_payload()))
        self.auth(self.staff)
        preview = self.preview({"mode": "live"})
        self.assertEqual(preview.status_code, 400)
        body = preview.json()
        self.assertFalse(body["valid"])
        self.assertFalse(body["auth_key_configured"])
        self.assertIn(AUTH_KEY_ENV_VAR, body["errors"][0])
        self.assertEqual(Indicator.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(opener.calls, [])

        sync = self.sync({"mode": "live"})
        self.assertEqual(sync.status_code, 200)
        run = FeedSyncRun.objects.get()
        self.assertEqual(run.status, FeedSyncRunStatus.FAILED)
        self.assertEqual(run.mode, FeedSyncRunMode.LIVE)
        self.assertEqual(run.records_failed, 1)
        self.assertIn(AUTH_KEY_ENV_VAR, run.error_summary)
        self.assertTrue(Notification.objects.exists())
        self.assertEqual(opener.calls, [])


class Category03ApiKeyHandlingWithoutDisclosure(URLhausBase):
    """3. API key is used as a header only and never disclosed."""

    def test_auth_key_sent_as_header_only_and_never_disclosed(self):
        self.set_auth_key(SECRET_SENTINEL)
        opener, _ = self.mock_live(
            self.json_response(self.live_payload()),
            self.json_response({}, status=401),
        )
        connector = URLhausConnector(live=True)
        payload = connector.fetch()
        self.assertEqual(payload["query_status"], "ok")
        self.assertEqual(len(opener.calls), 1)
        call = opener.calls[0]
        self.assertEqual(call["method"], "GET")
        normalized_headers = {key.lower(): value for key, value in call["headers"].items()}
        self.assertEqual(normalized_headers["auth-key"], SECRET_SENTINEL)
        self.assertEqual(call["url"], connector.source_url)
        self.assertLessEqual(call["timeout"], 60)
        self.assertNotIn(SECRET_SENTINEL, str(connector.__dict__))

        with self.assertLogs("apps.feeds.connectors.urlhaus", level="WARNING") as logs:
            self.auth(self.staff)
            failed = self.sync({"mode": "live"})
        serialized = json.dumps(failed.json(), default=str)
        self.assertNotIn(SECRET_SENTINEL, serialized)
        self.assertNotIn(SECRET_SENTINEL, "\n".join(logs.output))
        run = FeedSyncRun.objects.get()
        self.assertNotIn(SECRET_SENTINEL, run.error_summary + " " + str(run.__dict__))
        notification = Notification.objects.first()
        if notification is not None:
            self.assertNotIn(SECRET_SENTINEL, notification.message)

    def test_secret_in_upstream_error_is_redacted(self):
        self.set_auth_key(SECRET_SENTINEL)
        opener, _ = self.mock_live(
            URLError(f"Auth-Key: {SECRET_SENTINEL} was rejected")
        )
        connector = URLhausConnector(live=True, max_retries=0)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "network_error")
        self.assertNotIn(SECRET_SENTINEL, str(ctx.exception))
        self.assertEqual(len(opener.calls), 1)

    def test_malformed_auth_key_rejected_without_echo(self):
        self.set_auth_key("BAD\r\nKEY_12345678")
        self.mock_live()
        connector = URLhausConnector(live=True)
        self.assertTrue(connector.auth_key_configured)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "invalid_auth_key")
        self.assertNotIn("BAD", str(ctx.exception))


class Category04FixtureParsing(URLhausBase):
    """4. Fixture parsing and allowlisted metadata."""

    def test_fixture_preview_parses_allowlisted_fields_only(self):
        self.auth(self.staff)
        response = self.preview()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["valid"], True)
        self.assertEqual(body["source"], "urlhaus")
        self.assertEqual(body["mode"], "fixture")
        self.assertEqual(body["fixture"], "urlhaus_test_fixture")
        self.assertEqual(body["no_external_api_called"], True)
        self.assertEqual(body["disclaimer"], URLHAUS_DISCLAIMER)
        self.assertEqual(body["query_status"], "ok")
        self.assertEqual(body["summary"]["valid_records"], 3)
        self.assertEqual(body["summary"]["invalid_records"], 0)
        self.assertEqual(body["summary"]["records_skipped"], 1)
        self.assertEqual(body["summary"]["new_indicators"], 3)
        self.assertTrue(
            any("duplicate external_id" in notice for notice in body["notices"])
        )

        first = body["to_create"][0]
        self.assertEqual(
            first["external_id"], "http://malware-fixture.example.invalid/dropper/fixture-only.bin"
        )
        self.assertEqual(first["external_type"], "url")
        self.assertEqual(first["data_classification"], "simulated")
        self.assertEqual(
            first["provenance_url"], "https://example.invalid/urlhaus-fixture/209901/"
        )
        metadata = first["fields"]["raw_metadata"]
        self.assertEqual(
            set(metadata),
            {
                "fixture",
                "original_url",
                "urlhaus_id",
                "url_status",
                "host",
                "threat",
                "tags",
                "blacklists",
                "larted",
            },
        )
        self.assertTrue(metadata["fixture"])
        self.assertEqual(metadata["urlhaus_id"], "209901")
        self.assertEqual(metadata["blacklists"], {"surbl": "not listed", "spamhaus_dbl": "not listed"})
        serialized = json.dumps(body, default=str)
        self.assertNotIn("fixture_reporter_do_not_store", serialized)
        self.assertNotIn("should_not_be_stored", serialized)
        self.assertNotIn("unexpected_list", serialized)
        # The second entry normalizes to the same URL as the first.
        self.assertEqual(
            body["to_create"][1]["external_id"],
            "https://minimal-fixture.example.invalid/",
        )


class Category05InvalidResponseSchema(URLhausBase):
    """5. Invalid response schema rejected."""

    def test_malformed_fixture_rejected_via_preview_and_sync(self):
        self.auth(self.staff)
        preview = self.preview({"fixture": "urlhaus_malformed_fixture"})
        self.assertEqual(preview.status_code, 400)
        self.assertFalse(preview.json()["valid"])
        self.assertIn("urls", preview.json()["errors"][0])

        sync = self.sync({"fixture": "urlhaus_malformed_fixture"})
        run = sync.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertEqual(run["records_failed"], 1)
        self.assertEqual(Indicator.objects.count(), 0)

    def test_validate_document_rejects_unexpected_structures(self):
        connector = URLhausConnector()
        for bad in (
            ["not", "an", "object"],
            {"urls": []},
            {"query_status": "http_get_expected", "urls": []},
            {"query_status": "ok", "urls": {}},
        ):
            with self.assertRaises(ConnectorValidationError):
                connector.validate_document(bad)
        result = connector.parse({"query_status": "no_results"})
        self.assertEqual(result.query_status, "no_results")
        self.assertEqual(result.records, [])

    def test_live_invalid_json_and_schema_rejected(self):
        self.set_auth_key()
        self.auth(self.staff)
        opener, _ = self.mock_live(
            FakeResponse(b"not-json", headers={"Content-Type": "application/json"}),
            self.json_response({"query_status": "invalid_query", "urls": []}),
        )
        first = self.sync({"mode": "live"})
        self.assertEqual(first.json()["run"]["status"], FeedSyncRunStatus.FAILED)
        self.assertIn("not valid UTF-8 JSON", first.json()["run"]["error_summary"])
        second = self.sync({"mode": "live"})
        self.assertEqual(second.json()["run"]["status"], FeedSyncRunStatus.FAILED)
        self.assertIn("Unexpected URLhaus query_status", second.json()["run"]["error_summary"])
        self.assertEqual(len(opener.calls), 2)


class Category06InvalidUrlRejection(URLhausBase):
    """6. Invalid URLs and provenance links are rejected and isolated."""

    def test_invalid_records_fixture_isolates_per_record_errors(self):
        self.auth(self.staff)
        preview = self.preview({"fixture": "urlhaus_invalid_records_fixture"})
        self.assertEqual(preview.status_code, 200)
        body = preview.json()
        self.assertEqual(body["summary"]["valid_records"], 1)
        self.assertEqual(body["summary"]["invalid_records"], 6)
        self.assertEqual(len(body["errors"]), 6)
        self.assertEqual(
            body["to_create"][0]["external_id"], "https://valid-fixture.example.invalid/check"
        )

    def test_normalize_url_rejections(self):
        invalid = (
            None,
            123,
            "",
            "ftp://bad-fixture.example.invalid/file",
            "http://user:pass@bad-fixture.example.invalid/file",
            "https://bad-fixture.example.invalid:notaport/file",
            "https://" + ("a" * 300) + ".example.invalid/path",
        )
        for value in invalid:
            with self.subTest(value=str(value)[:60]):
                with self.assertRaises(ValueError):
                    normalize_url(value)

    def test_invalid_provenance_reference_rejected(self):
        connector = URLhausConnector(fixture=True)
        with self.assertRaises(ValueError):
            connector.normalize_record(
                {
                    "url": "https://valid-fixture.example.invalid/check",
                    "urlhaus_reference": "http://untrusted.example.invalid/url/123/",
                }
            )


class Category07UrlNormalization(URLhausBase):
    """7. Consistent URL normalization and timestamp validation."""

    def test_url_normalization_rules(self):
        cases = (
            (
                "HTTP://MALWARE-FIXTURE.Example.INVALID:80/dropper/fixture-only.bin#frag",
                "http://malware-fixture.example.invalid/dropper/fixture-only.bin",
            ),
            (
                "https://minimal-fixture.example.invalid:443/",
                "https://minimal-fixture.example.invalid/",
            ),
            (
                "https://gate-fixture.example.invalid",
                "https://gate-fixture.example.invalid/",
            ),
            (
                "HTTPS://GATE-FIXTURE.EXAMPLE.INVALID:8443/a?b=1#top",
                "https://gate-fixture.example.invalid:8443/a?b=1",
            ),
            (
                "http://[2001:db8::1]:80/path",
                "http://[2001:db8::1]/path",
            ),
        )
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_url(raw), expected)

        connector = URLhausConnector(fixture=True)
        record = connector.normalize_record(
            {
                "url": "HTTP://MALWARE-FIXTURE.Example.INVALID:80/dropper/fixture-only.bin#frag",
                "urlhaus_reference": "https://example.invalid/urlhaus-fixture/209901/",
            }
        )
        self.assertEqual(
            record.raw_metadata["original_url"],
            "HTTP://MALWARE-FIXTURE.Example.INVALID:80/dropper/fixture-only.bin#frag",
        )

    def test_timestamp_validation(self):
        expected = _parse_utc_timestamp("2099-01-01 09:02:05 UTC")
        self.assertEqual(expected.isoformat(), "2099-01-01T09:02:05+00:00")
        self.assertEqual(
            _parse_utc_timestamp("2099-01-01T09:02:07Z").isoformat(),
            "2099-01-01T09:02:07+00:00",
        )
        self.assertEqual(_parse_utc_timestamp(""), None)
        self.assertEqual(_parse_utc_timestamp(None), None)
        with self.assertRaises(ValueError):
            _parse_utc_timestamp("not-a-timestamp")
        with self.assertRaises(ValueError):
            _parse_utc_timestamp(12345)


class Category08DuplicateIndicatorPrevention(URLhausBase):
    """8. Duplicate URL indicators are prevented."""

    def test_in_document_and_cross_sync_duplicates(self):
        self.auth(self.staff)
        first = self.sync()
        self.assertEqual(first.json()["run"]["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(first.json()["run"]["records_created"], 3)
        self.assertEqual(first.json()["run"]["records_skipped"], 1)
        self.assertEqual(Indicator.objects.filter(indicator_type=IndicatorType.URL).count(), 3)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 3)

        preview = self.preview()
        self.assertEqual(preview.json()["summary"]["unchanged_records"], 3)
        self.assertEqual(preview.json()["summary"]["new_indicators"], 0)

        second = self.sync()
        run = second.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run["records_created"], 0)
        self.assertEqual(run["records_updated"], 0)
        self.assertEqual(run["records_failed"], 0)
        self.assertEqual(Indicator.objects.filter(indicator_type=IndicatorType.URL).count(), 3)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 3)

    def test_existing_analyst_indicator_with_same_url_not_overwritten(self):
        url = "http://malware-fixture.example.invalid/dropper/fixture-only.bin"
        existing = Indicator(
            indicator_type=IndicatorType.URL,
            value=url.upper(),
            description="Analyst-entered description must remain.",
        )
        existing.full_clean()
        existing.save()
        existing.confidence_level = "high"
        existing.save(update_fields=["confidence_level"])

        self.auth(self.staff)
        self.sync()
        existing.refresh_from_db()
        self.assertEqual(existing.description, "Analyst-entered description must remain.")
        self.assertEqual(existing.confidence_level, "high")
        self.assertEqual(Indicator.objects.filter(indicator_type=IndicatorType.URL).count(), 3)
        ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source, external_id=url
        )
        self.assertEqual(ref.indicator_id, existing.pk)


class Category09ProvenanceTracking(URLhausBase):
    """9. Provenance tracking and classification visibility."""

    def test_fixture_and_public_provenance_classification(self):
        self.auth(self.staff)
        self.sync()
        fixture_ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source,
            external_id="http://malware-fixture.example.invalid/dropper/fixture-only.bin",
        )
        self.assertEqual(fixture_ref.external_type, ExternalIndicatorType.URL)
        self.assertIsNone(fixture_ref.vulnerability_id)
        self.assertIsNotNone(fixture_ref.indicator_id)
        self.assertEqual(
            fixture_ref.provenance_url, "https://example.invalid/urlhaus-fixture/209901/"
        )
        self.assertTrue(fixture_ref.raw_metadata["fixture"])

        from .serializers import ExternalIndicatorRefSerializer

        self.assertEqual(
            ExternalIndicatorRefSerializer(fixture_ref).data["data_classification"],
            "simulated",
        )

        self.set_auth_key()
        self.mock_live(self.json_response(self.live_payload()))
        live_sync = self.sync({"mode": "live"})
        self.assertEqual(live_sync.json()["run"]["status"], FeedSyncRunStatus.SUCCESS)
        public_ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source,
            external_id="https://live-mock.example.invalid/path/fixture.bin",
        )
        self.assertFalse(public_ref.raw_metadata.get("fixture"))
        self.assertEqual(
            public_ref.provenance_url, "https://urlhaus.abuse.ch/url/900001/"
        )
        self.assertEqual(
            ExternalIndicatorRefSerializer(public_ref).data["data_classification"],
            "public",
        )
        self.assertEqual(
            public_ref.raw_metadata.get("reporter"), None
        )
        self.assertNotIn("payloads", public_ref.raw_metadata)

    def test_classification_conflict_protects_fixture_ref(self):
        self.auth(self.staff)
        self.sync()
        fixture_url = "http://malware-fixture.example.invalid/dropper/fixture-only.bin"
        self.set_auth_key()
        payload = self.live_payload(
            [
                {
                    "id": "900002",
                    "urlhaus_reference": "https://urlhaus.abuse.ch/url/900002/",
                    "url": fixture_url,
                    "url_status": "online",
                    "date_added": "2099-02-01 00:00:00 UTC",
                }
            ]
        )
        self.mock_live(self.json_response(payload))
        response = self.sync({"mode": "live"})
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run["records_skipped"], 1)
        ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source, external_id=fixture_url
        )
        self.assertTrue(ref.raw_metadata["fixture"])
        self.assertEqual(ref.provenance_url, "https://example.invalid/urlhaus-fixture/209901/")
        indicator = Indicator.objects.get(value=fixture_url, indicator_type=IndicatorType.URL)
        self.assertTrue(indicator.description.startswith(FIXTURE_MARKER.strip()))


class Category10FixtureDryRunZeroWrites(URLhausBase):
    """10. Fixture dry-run preview performs zero DB writes."""

    def test_preview_writes_nothing(self):
        self.make_demo_records()
        self.auth(self.staff)
        models = (
            Indicator,
            ExternalIndicatorRef,
            FeedSyncRun,
            FeedSource,
            Vulnerability,
            Evidence,
            InvestigationCase,
            Relationship,
            RiskAssessment,
        )
        before = {model: model.objects.count() for model in models}
        with CaptureQueriesContext(connection) as ctx:
            response = self.preview()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["summary"]["new_indicators"], 3)
        for model, count in before.items():
            self.assertEqual(model.objects.count(), count, model.__name__)
        for query in ctx.captured_queries:
            self.assertFalse(
                query["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")),
                query["sql"],
            )


class Category11FixtureIngestion(URLhausBase):
    """11. Fixture ingestion with accurate FeedSyncRun counters."""

    def test_fixture_ingestion_creates_indicators_and_refs(self):
        self.auth(self.staff)
        response = self.sync()
        self.assertEqual(response.status_code, 200)
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run["mode"], FeedSyncRunMode.FIXTURE)
        self.assertEqual(run["records_fetched"], 3)
        self.assertEqual(run["records_created"], 3)
        self.assertEqual(run["records_updated"], 0)
        self.assertEqual(run["records_skipped"], 1)
        self.assertEqual(run["records_failed"], 0)
        self.assertEqual(run["error_summary"], "")
        self.assertIsNone(run["source_retrieved_at"])
        self.assertFalse(response.json()["no_external_api_called"] is False)
        self.assertEqual(response.json()["disclaimer"], URLHAUS_DISCLAIMER)
        self.source.refresh_from_db()
        self.assertIsNotNone(self.source.last_synced_at)

        self.assertEqual(Indicator.objects.filter(indicator_type=IndicatorType.URL).count(), 3)
        first = Indicator.objects.get(
            value="http://malware-fixture.example.invalid/dropper/fixture-only.bin"
        )
        self.assertTrue(first.description.startswith(FIXTURE_MARKER.strip()))
        self.assertEqual(first.confidence_level, "medium")
        self.assertEqual(first.first_seen.isoformat(), "2099-01-01")
        self.assertEqual(first.last_seen.isoformat(), "2099-01-01")


class Category12RepeatedIngestionIdempotency(URLhausBase):
    """12. Repeated ingestion is idempotent."""

    def test_second_sync_makes_no_changes(self):
        self.auth(self.staff)
        self.sync()
        before = list(
            Indicator.objects.values("id", "value", "description", "confidence_level", "first_seen", "last_seen")
        )
        refs_before = list(ExternalIndicatorRef.objects.values("id", "indicator_id", "external_id", "raw_metadata"))
        second = self.sync()
        run = second.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(run["records_created"], 0)
        self.assertEqual(run["records_updated"], 0)
        self.assertEqual(run["records_failed"], 0)
        self.assertEqual(
            list(
                Indicator.objects.values("id", "value", "description", "confidence_level", "first_seen", "last_seen")
            ),
            before,
        )
        self.assertEqual(
            list(ExternalIndicatorRef.objects.values("id", "indicator_id", "external_id", "raw_metadata")),
            refs_before,
        )


class Category13MissingMetadata(URLhausBase):
    """13. Missing metadata is handled safely."""

    def test_minimal_record_without_optional_fields(self):
        self.auth(self.staff)
        self.sync()
        indicator = Indicator.objects.get(value="https://minimal-fixture.example.invalid/")
        self.assertIsNone(indicator.first_seen)
        self.assertIsNone(indicator.last_seen)
        ref = ExternalIndicatorRef.objects.get(
            feed_source=self.source, external_id="https://minimal-fixture.example.invalid/"
        )
        self.assertEqual(ref.provenance_url, "https://example.invalid/urlhaus-fixture/209903/")
        self.assertEqual(
            ref.raw_metadata,
            {
                "fixture": True,
                "original_url": "https://minimal-fixture.example.invalid:443/",
                "urlhaus_id": "209903",
            },
        )

    def test_unknown_optional_enum_ignored(self):
        connector = URLhausConnector(fixture=True)
        record = connector.normalize_record(
            {
                "url": "https://gate-fixture.example.invalid/landing",
                "urlhaus_reference": "https://example.invalid/urlhaus-fixture/209904/",
                "url_status": "unexpected_status",
                "threat": "unexpected_threat",
                "larted": "maybe",
                "tags": ["valid-tag", 123],
                "blacklists": {"unexpected": "listed"},
            }
        )
        self.assertEqual(record.raw_metadata, {"fixture": True, "original_url": record.raw_metadata["original_url"], "tags": ["valid-tag"]})


class Category14MalformedRecords(URLhausBase):
    """14. Malformed records are isolated with accurate counters."""

    def test_invalid_records_fixture_sync_is_partial(self):
        self.auth(self.staff)
        response = self.sync({"fixture": "urlhaus_invalid_records_fixture"})
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.PARTIAL)
        self.assertEqual(run["records_created"], 1)
        self.assertEqual(run["records_failed"], 6)
        self.assertEqual(run["error_summary"].count(" | "), 5)
        self.assertEqual(Indicator.objects.filter(indicator_type=IndicatorType.URL).count(), 1)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 1)
        self.assertFalse(Indicator.objects.filter(value__contains="bad-fixture").exists())

    def test_malformed_fixture_sync_fails_without_writes(self):
        self.auth(self.staff)
        response = self.sync({"fixture": "urlhaus_malformed_fixture"})
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertEqual(run["records_failed"], 1)
        self.assertEqual(Indicator.objects.count(), 0)
        self.assertEqual(ExternalIndicatorRef.objects.count(), 0)


class Category15HttpTimeoutBehavior(URLhausBase):
    """15. HTTP timeout behavior using mocks."""

    def test_timeout_retries_then_fails(self):
        self.set_auth_key()
        opener, sleep_mock = self.mock_live(
            TimeoutError("timed out"),
            TimeoutError("timed out"),
            TimeoutError("timed out"),
        )
        connector = URLhausConnector(live=True)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "timeout")
        self.assertEqual(len(opener.calls), 3)
        self.assertEqual(sleep_mock.call_count, 2)

    def test_urllib_timeout_in_sync(self):
        self.set_auth_key()
        self.mock_live(URLError("timed out"), URLError("timed out"), URLError("timed out"))
        self.auth(self.staff)
        response = self.sync({"mode": "live"})
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertIn("timeout", run["error_summary"])
        self.assertEqual(Indicator.objects.count(), 0)


class Category16Http4xxHandling(URLhausBase):
    """16. HTTP 4xx errors are handled without retry."""

    def test_4xx_not_retried_and_sanitized(self):
        self.set_auth_key()
        for index, code in enumerate((400, 401, 403), start=1):
            with self.subTest(code=code):
                opener, _ = self.mock_live(self.json_response({}, status=code))
                self.auth(self.staff)
                response = self.sync({"mode": "live"})
                self.assertEqual(len(opener.calls), 1)
                run = response.json()["run"]
                self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
                self.assertIn(f"HTTP {code}", run["error_summary"])
                self.assertNotIn(FAKE_AUTH_KEY, run["error_summary"])
                self.assertEqual(Notification.objects.count(), index)


class Category17Http429Handling(URLhausBase):
    """17. HTTP 429 rate limiting uses bounded retries/backoff."""

    def test_429_retry_after_capped_and_recovers(self):
        self.set_auth_key()
        headers = {"Content-Type": "application/json", "Retry-After": "60"}
        opener, sleep_mock = self.mock_live(
            self.json_response({"query_status": "rate_limited"}, status=429, headers=headers),
            self.json_response(self.live_payload()),
        )
        self.auth(self.staff)
        response = self.sync({"mode": "live"})
        self.assertEqual(response.json()["run"]["status"], FeedSyncRunStatus.SUCCESS)
        self.assertEqual(len(opener.calls), 2)
        sleep_mock.assert_called_once_with(5.0)
        self.assertEqual(Indicator.objects.count(), 1)

    def test_429_exhausted_returns_rate_limited(self):
        self.set_auth_key()
        self.mock_live(
            self.json_response({}, status=429),
            self.json_response({}, status=429),
            self.json_response({}, status=429),
        )
        connector = URLhausConnector(live=True)
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "rate_limited")
        self.assertEqual(connector.attempts, 3)


class Category18Http5xxHandling(URLhausBase):
    """18. HTTP 5xx handling with bounded retries."""

    def test_5xx_recovers_on_retry(self):
        self.set_auth_key()
        opener, _ = self.mock_live(
            self.json_response({}, status=503),
            self.json_response(self.live_payload()),
        )
        self.auth(self.staff)
        preview = self.preview({"mode": "live"})
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["http_status"], 200)
        self.assertEqual(preview.json()["attempts"], 2)
        self.assertIsNotNone(preview.json()["retrieved_at"])
        self.assertEqual(len(opener.calls), 2)
        self.assertEqual(Indicator.objects.count(), 0)

    def test_5xx_exhausted_fails_sanitized(self):
        self.set_auth_key()
        self.mock_live(
            self.json_response({}, status=500),
            self.json_response({}, status=500),
            self.json_response({}, status=500),
        )
        self.auth(self.staff)
        response = self.sync({"mode": "live"})
        run = response.json()["run"]
        self.assertEqual(run["status"], FeedSyncRunStatus.FAILED)
        self.assertIn("HTTP 500", run["error_summary"])
        self.assertEqual(Indicator.objects.count(), 0)


class Category19BoundedRetries(URLhausBase):
    """19. Retries and backoff are strictly bounded."""

    def test_max_retries_zero(self):
        self.set_auth_key()
        opener, sleep_mock = self.mock_live(self.json_response({}, status=500))
        connector = URLhausConnector(live=True, max_retries=0)
        with self.assertRaises(ConnectorFetchError):
            connector.fetch()
        self.assertEqual(len(opener.calls), 1)
        self.assertEqual(sleep_mock.call_count, 0)
        self.assertEqual(connector.attempts, 1)

    def test_backoff_and_retry_after_capped(self):
        connector = URLhausConnector(live=True, backoff_seconds=100)
        self.assertEqual(connector._backoff_delay(3), 5.0)
        self.assertEqual(connector._backoff_delay(0, "999"), 5.0)
        self.assertEqual(connector.max_bytes, 10 * 1024 * 1024)


class Category20ResponseSizeLimits(URLhausBase):
    """20. Response size and content type limits."""

    def test_declared_content_length_over_limit(self):
        self.set_auth_key()
        connector = URLhausConnector(live=True, max_bytes=65536)
        opener, _ = self.mock_live(
            FakeResponse(
                b"{}",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(65537),
                },
            )
        )
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "oversized_response")
        self.assertEqual(len(opener.calls), 1)

    def test_actual_body_over_limit(self):
        self.set_auth_key()
        connector = URLhausConnector(live=True, max_bytes=65536)
        self.mock_live(FakeResponse(b"x" * 65537))
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "oversized_response")

    def test_non_json_content_type_rejected(self):
        self.set_auth_key()
        connector = URLhausConnector(live=True)
        self.mock_live(FakeResponse(b"<html>bad</html>", headers={"Content-Type": "text/html"}))
        with self.assertRaises(ConnectorFetchError) as ctx:
            connector.fetch()
        self.assertEqual(ctx.exception.reason, "invalid_content_type")


class Category21StaffOnlyPermissions(URLhausBase):
    """21. Staff permissions succeed."""

    def test_staff_can_preview_and_sync(self):
        self.auth(self.staff)
        self.assertEqual(self.preview().status_code, 200)
        self.assertEqual(self.sync().status_code, 200)
        self.assertEqual(FeedSyncRun.objects.count(), 1)


class Category22AnonymousRejection(URLhausBase):
    """22. Anonymous requests are rejected."""

    def test_anonymous_rejected(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.preview().status_code, 403)
        self.assertEqual(self.sync().status_code, 403)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(Indicator.objects.count(), 0)


class Category23NonStaffRejection(URLhausBase):
    """23. Authenticated non-staff requests are rejected."""

    def test_non_staff_rejected(self):
        self.auth(self.non_staff)
        self.assertEqual(self.preview().status_code, 403)
        self.assertEqual(self.sync().status_code, 403)
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(Indicator.objects.count(), 0)


class Category24DisabledSourceRejection(URLhausBase):
    """24. Disabled source and server kill switch are enforced."""

    def test_disabled_source_rejects_sync(self):
        self.source.enabled = False
        self.source.save(update_fields=["enabled"])
        self.auth(self.staff)
        response = self.sync()
        self.assertEqual(response.status_code, 400)
        self.assertIn("disabled", response.json()["detail"])
        self.assertEqual(FeedSyncRun.objects.count(), 0)
        self.assertEqual(self.preview().status_code, 200)
        self.assertEqual(Indicator.objects.count(), 0)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

    @override_settings(FEED_LIVE_ENABLED=False)
    def test_server_kill_switch_blocks_live_mode(self):
        self.set_auth_key()
        self.mock_live()
        self.auth(self.staff)
        self.assertEqual(self.preview({"mode": "live"}).status_code, 400)
        self.assertEqual(self.sync({"mode": "live"}).status_code, 400)
        self.assertEqual(FeedSyncRun.objects.count(), 0)

    def test_source_scoped_fixtures_and_anti_forgery(self):
        self.auth(self.staff)
        self.assertEqual(
            self.preview({"fixture": "cisa_kev_test_fixture"}).status_code, 400
        )
        self.assertEqual(
            self.sync({"fixture": "cisa_kev_test_fixture"}).status_code, 400
        )
        forbidden = self.preview(
            {
                "mode": "live",
                "status": "success",
                "records_created": 999,
                "auth_key": SECRET_SENTINEL,
                "url": "https://evil.example.invalid",
            }
        )
        self.assertEqual(forbidden.status_code, 400)
        self.assertEqual(len(URLHAUS_FIXTURES), 3)
        with self.assertRaises(Exception):
            load_fixture_payload("../../etc/passwd", feed_source=self.source)


class Category25ExistingCisaRecordsUnchanged(URLhausBase):
    """25. Existing CISA KEV Vulnerability rows remain unchanged."""

    def test_cisa_vulnerabilities_unchanged_after_urlhaus_sync(self):
        self.make_cisa_baseline()
        before = list(Vulnerability.objects.values().order_by("cve_id"))
        self.assertEqual(len(before), 3)
        self.auth(self.staff)
        self.sync()
        self.set_auth_key()
        self.mock_live(self.json_response(self.live_payload()))
        self.sync({"mode": "live"})
        self.assertEqual(
            list(Vulnerability.objects.values().order_by("cve_id")), before
        )
        self.assertFalse(
            Vulnerability.objects.filter(source__icontains="URLhaus").exists()
        )


class Category26ExistingCisaProvenanceUnchanged(URLhausBase):
    """26. Existing CISA KEV provenance remains unchanged."""

    def test_cisa_provenance_refs_unchanged(self):
        self.make_cisa_baseline()
        cisa_refs_before = list(
            ExternalIndicatorRef.objects.filter(feed_source__slug="cisa-kev")
            .values()
            .order_by("external_id")
        )
        self.assertEqual(len(cisa_refs_before), 3)
        self.auth(self.staff)
        self.sync()
        cisa_refs_after = list(
            ExternalIndicatorRef.objects.filter(feed_source__slug="cisa-kev")
            .values()
            .order_by("external_id")
        )
        self.assertEqual(cisa_refs_after, cisa_refs_before)
        urlhaus_refs = ExternalIndicatorRef.objects.filter(feed_source=self.source)
        self.assertEqual(urlhaus_refs.count(), 3)
        for ref in urlhaus_refs:
            self.assertIsNone(ref.vulnerability_id)
            self.assertEqual(ref.external_type, ExternalIndicatorType.URL)


class Category27ExistingRiskScoringUnchanged(URLhausBase):
    """27. Existing risk scoring behavior and results unchanged."""

    def test_risk_scoring_output_and_assessments_unchanged(self):
        indicator, _ = self.make_demo_records()
        before = json.dumps(compute_risk_assessment("indicator", indicator), default=str)
        assessments_before = list(RiskAssessment.objects.values().order_by("id"))
        self.auth(self.staff)
        self.sync()
        after = json.dumps(compute_risk_assessment("indicator", indicator), default=str)
        self.assertEqual(after, before)
        self.assertEqual(
            list(RiskAssessment.objects.values().order_by("id")), assessments_before
        )
        calculate = self.client.post(
            "/api/analysis/risk-scores/calculate/",
            {"entity_type": "indicator", "entity_id": indicator.pk},
            format="json",
        )
        self.assertIn(calculate.status_code, (200, 201))
        self.assertIn("overall_score", calculate.json())
        self.assertEqual(self.client.get("/api/analysis/risk-scores/").status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/analysis/similarities/",
                {"entity_type": "indicator", "id": indicator.pk},
            ).status_code,
            200,
        )


class Category28ReportsGraphTimelineCasesUnchanged(URLhausBase):
    """28. Existing reports, graph, timeline and cases remain functional/unchanged."""

    def _snapshot(self):
        report = build_report_data(user=self.staff)
        report.pop("generated_at", None)  # Volatile timestamp, not report content.
        return json.dumps(
            {
                "graph": build_graph(),
                "timeline": build_timeline(),
                "report": report,
            },
            default=str,
        )

    def test_zero_write_preview_leaves_reports_graph_timeline_cases_identical(self):
        self.make_demo_records()
        case = InvestigationCase.objects.create(
            title="Fictional demo case",
            description="[TEST FIXTURE] Fictional case.",
            created_by=self.staff,
        )
        self.auth(self.staff)
        snapshot = self._snapshot()
        cases_before = list(InvestigationCase.objects.values())
        self.set_auth_key()
        self.mock_live(self.json_response(self.live_payload()))
        response = self.preview({"mode": "live"})
        self.assertEqual(response.status_code, 200)
        snapshot_after = self._snapshot()
        self.assertEqual(snapshot_after, snapshot)
        self.assertEqual(list(InvestigationCase.objects.values()), cases_before)
        self.assertEqual(InvestigationCase.objects.get(pk=case.pk).title, "Fictional demo case")

    def test_fixture_ingestion_does_not_create_relationships_evidence_or_cases(self):
        self.make_demo_records()
        InvestigationCase.objects.create(
            title="Fictional demo case",
            description="[TEST FIXTURE] Fictional case.",
            created_by=self.staff,
        )
        evidence_before = list(Evidence.objects.values().order_by("id"))
        relationships_before = list(Relationship.objects.values().order_by("id"))
        cases_before = list(InvestigationCase.objects.values().order_by("id"))
        assessments_before = list(RiskAssessment.objects.values().order_by("id"))

        self.auth(self.staff)
        self.sync()

        self.assertEqual(list(Evidence.objects.values().order_by("id")), evidence_before)
        self.assertEqual(
            list(Relationship.objects.values().order_by("id")), relationships_before
        )
        self.assertEqual(list(InvestigationCase.objects.values().order_by("id")), cases_before)
        self.assertEqual(
            list(RiskAssessment.objects.values().order_by("id")), assessments_before
        )
        for url in (
            "/api/actors/",
            "/api/intelligence/indicators/",
            "/api/relationships/graph/",
            "/api/intelligence/timeline/",
            "/api/reports/",
            "/api/cases/",
            "/api/analysis/risk-scores/summary/",
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
