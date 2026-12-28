"""CISA KEV JSON schema connector (fixture mode and explicit read-only live mode).

Official live source (only URL this connector will ever request):
https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json

Official schema fields handled: catalogVersion, dateReleased, count, and
vulnerabilities[] with cveID, vendorProject, product, vulnerabilityName,
dateAdded, shortDescription, requiredAction, dueDate,
knownRansomwareCampaignUse, forensicTriage, notes, cwes.

Safety contract:
- Three distinct modes: `fixture` (local whitelisted JSON only), `parse_only`
  (document parsing only, no HTTP), and `live` (explicitly enabled read-only
  GET of the official JSON catalog using stdlib urllib with strict limits).
- No redirects, no arbitrary client URLs, no authentication headers or secrets.
- Only an explicit allowlist of safe text metadata is retained.
- Downloaded JSON is parsed with `json.loads` only; never executed.
- No actor attribution, relationships, or local-system vulnerability claims.
- Fixture mode labels every record `simulated` with a test-only source name,
  example.invalid provenance URL, and explicit [TEST FIXTURE] text markers.
"""

import json
import logging
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone as django_timezone

from apps.common import DataClassification

from ..models import (
    RansomwareCampaignUse,
    normalize_cve_id,
    sanitize_error_summary,
)
from .base import BaseFeedConnector, ConnectorFetchError, ConnectorValidationError, NormalizedRecord

logger = logging.getLogger(__name__)

OFFICIAL_CISA_KEV_JSON_URL = (
    "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
)
LIVE_CATALOG_URL = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
FIXTURE_CATALOG_URL = "https://example.invalid/cisa-kev-fixture"
FIXTURE_SOURCE_NAME = "CISA KEV (test fixture)"
FIXTURE_MARKER = "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] "
CONNECTOR_USER_AGENT = "DWTIS-CISA-KEV-Connector/1.0 (read-only public JSON catalog)"

RETRYABLE_HTTP_STATUS = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_AFTER_SECONDS = 5.0
MAX_BACKOFF_SECONDS = 5.0
DEFAULT_HTTP_TIMEOUT_SECONDS = 15
DEFAULT_HTTP_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_HTTP_MAX_RETRIES = 2
DEFAULT_HTTP_BACKOFF_SECONDS = 1.0

RANSOMWARE_USE_MAP = {
    "known": RansomwareCampaignUse.YES,
    "not known": RansomwareCampaignUse.NO,
    "unknown": RansomwareCampaignUse.UNKNOWN,
    "": RansomwareCampaignUse.UNKNOWN,
}
CWE_TOKEN_PATTERN = re.compile(r"CWE-\d{1,5}", re.IGNORECASE)

TEXT_LIMITS = {
    "vendorProject": 200,
    "product": 200,
    "vulnerabilityName": 300,
    "shortDescription": 2000,
    "requiredAction": 2000,
    "notes": 3000,
    "forensicTriage": 1000,
}


def _setting_int(name, default, minimum, maximum):
    try:
        return max(minimum, min(int(getattr(settings, name, default)), maximum))
    except (TypeError, ValueError):
        return default


def _setting_float(name, default, minimum, maximum):
    try:
        return max(minimum, min(float(getattr(settings, name, default)), maximum))
    except (TypeError, ValueError):
        return default


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so only the exact official CISA URL is ever contacted."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _parse_date(value, field_name):
    """Parse an ISO YYYY-MM-DD date or ISO datetime string; None when blank.

    The live CISA catalog supplies `dateReleased` as an ISO datetime with a
    trailing `Z` (e.g. `2026-12-23T17:48:01.4745Z`), while `dateAdded` and
    `dueDate` are plain dates.
    """
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be an ISO date or datetime string.")
    text = value.strip()
    try:
        if "T" in text or "t" in text:
            return datetime.fromisoformat(
                text.replace("Z", "+00:00").replace("z", "+00:00")
            ).date()
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO YYYY-MM-DD date or ISO datetime."
        ) from exc


def _extract_cwes(item):
    """Extract bounded, allowlisted CWE tokens from int lists or string encodings."""
    raw = item.get("cwes")
    safe = []
    if isinstance(raw, list):
        for value in raw[:20]:
            if isinstance(value, bool):
                continue
            if isinstance(value, int) and value > 0:
                safe.append(value)
            elif isinstance(value, str):
                match = CWE_TOKEN_PATTERN.search(value)
                if match:
                    safe.append(match.group(0).upper())
    elif isinstance(raw, str):
        for match in CWE_TOKEN_PATTERN.finditer(raw[:500]):
            safe.append(match.group(0).upper())
            if len(safe) >= 20:
                break
    return safe[:20]


def _clean_text(item, key, max_length, *, marker=""):
    """Return trimmed/bounded text when present and valid, else None."""
    if key not in item or item[key] is None:
        return None
    value = item[key]
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string.")
    cleaned = " ".join(value.split())[:max_length]
    if not cleaned:
        return None
    if marker and cleaned.startswith(marker):
        return cleaned
    return f"{marker}{cleaned}"


class CISAKEVConnector(BaseFeedConnector):
    """Normalize a documented CISA KEV JSON document into vulnerability records."""

    source_slug = "cisa-kev"

    def __init__(
        self,
        *,
        fixture=False,
        live=False,
        max_records=None,
        provenance_url_base=None,
        http_timeout=None,
        max_bytes=None,
        max_retries=None,
        backoff_seconds=None,
    ):
        super().__init__(max_records=max_records)
        if fixture and live:
            raise ConnectorValidationError("Fixture mode and live mode are mutually exclusive.")
        self.fixture_mode = bool(fixture)
        self.live_mode = bool(live)
        self.mode = "fixture" if self.fixture_mode else ("live" if self.live_mode else "parse_only")
        self.source_name = FIXTURE_SOURCE_NAME if fixture else "CISA KEV"
        self.data_classification = (
            DataClassification.SIMULATED if fixture else DataClassification.PUBLIC
        )
        self.provenance_url_base = provenance_url_base or (
            FIXTURE_CATALOG_URL if fixture else LIVE_CATALOG_URL
        )
        self.date_released = None
        self.http_timeout = max(
            1,
            min(
                float(
                    http_timeout
                    if http_timeout is not None
                    else _setting_int(
                        "FEED_HTTP_TIMEOUT", DEFAULT_HTTP_TIMEOUT_SECONDS, 1, 60
                    )
                ),
                60,
            ),
        )
        self.max_bytes = max(
            65536,
            min(
                int(
                    max_bytes
                    if max_bytes is not None
                    else _setting_int(
                        "FEED_HTTP_MAX_BYTES", DEFAULT_HTTP_MAX_BYTES, 65536, 50 * 1024 * 1024
                    )
                ),
                50 * 1024 * 1024,
            ),
        )
        self.max_retries = max(
            0,
            min(
                int(
                    max_retries
                    if max_retries is not None
                    else _setting_int("FEED_HTTP_MAX_RETRIES", DEFAULT_HTTP_MAX_RETRIES, 0, 4)
                ),
                4,
            ),
        )
        self.backoff_seconds = max(
            0,
            min(
                float(
                    backoff_seconds
                    if backoff_seconds is not None
                    else _setting_float(
                        "FEED_HTTP_BACKOFF_SECONDS", DEFAULT_HTTP_BACKOFF_SECONDS, 0, 5
                    )
                ),
                5,
            ),
        )
        self.retrieved_at = None
        self.source_url = OFFICIAL_CISA_KEV_JSON_URL if self.live_mode else ""
        self.http_status = None
        self.attempts = 0

    def _backoff_delay(self, attempt, retry_after=None):
        delay = min(self.backoff_seconds * (2**attempt), MAX_BACKOFF_SECONDS)
        if retry_after is not None:
            try:
                delay = max(delay, min(float(str(retry_after).strip()), MAX_RETRY_AFTER_SECONDS))
            except (TypeError, ValueError):
                pass
        return min(max(delay, 0), MAX_RETRY_AFTER_SECONDS)

    def _fetch_json(self):
        """Read-only GET of the official CISA JSON catalog with strict bounds."""
        opener = urllib.request.build_opener(_NoRedirectHandler())
        headers = {
            "Accept": "application/json",
            "User-Agent": CONNECTOR_USER_AGENT,
        }
        for attempt in range(self.max_retries + 1):
            self.attempts = attempt + 1
            request = urllib.request.Request(
                OFFICIAL_CISA_KEV_JSON_URL, headers=headers, method="GET"
            )
            try:
                with opener.open(request, timeout=self.http_timeout) as response:
                    self.http_status = int(getattr(response, "status", None) or response.getcode())
                    content_length = response.headers.get("Content-Length")
                    if content_length is not None:
                        try:
                            declared_length = int(content_length)
                        except (TypeError, ValueError):
                            declared_length = None
                        if declared_length is not None and declared_length > self.max_bytes:
                            raise ConnectorFetchError(
                                "Upstream response exceeds the configured size limit.",
                                reason="oversized_response",
                            )
                    content_type = (response.headers.get("Content-Type") or "").lower()
                    if any(marker in content_type for marker in ("text/html", "application/xml", "text/xml")):
                        raise ConnectorFetchError(
                            "Upstream response is not JSON.", reason="invalid_content_type"
                        )
                    raw = response.read(self.max_bytes + 1)
                if len(raw) > self.max_bytes:
                    raise ConnectorFetchError(
                        "Upstream response exceeds the configured size limit.",
                        reason="oversized_response",
                    )
                try:
                    payload = json.loads(raw.decode("utf-8-sig"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ConnectorFetchError(
                        "Upstream response is not valid UTF-8 JSON.", reason="invalid_json"
                    ) from exc
                self.retrieved_at = django_timezone.now().isoformat()
                return payload
            except urllib.error.HTTPError as exc:
                code = int(exc.code)
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                exc.close()
                if code in RETRYABLE_HTTP_STATUS and attempt < self.max_retries:
                    delay = self._backoff_delay(attempt, retry_after)
                    logger.warning(
                        "CISA KEV upstream HTTP %s (attempt %s/%s); retrying after bounded backoff.",
                        code,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                    time.sleep(delay)
                    continue
                reason = "rate_limited" if code == 429 else "http_error"
                logger.warning(
                    "CISA KEV upstream HTTP %s after %s attempt(s).", code, attempt + 1
                )
                raise ConnectorFetchError(
                    f"CISA KEV catalog returned HTTP {code} after {attempt + 1} attempt(s).",
                    reason=reason,
                ) from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                reason = (
                    "timeout"
                    if isinstance(exc, TimeoutError) or "timed out" in str(exc).lower()
                    else "network_error"
                )
                if attempt < self.max_retries:
                    delay = self._backoff_delay(attempt)
                    logger.warning(
                        "CISA KEV upstream %s (attempt %s/%s); retrying after bounded backoff.",
                        reason,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                    time.sleep(delay)
                    continue
                logger.warning("CISA KEV upstream %s after %s attempt(s).", reason, attempt + 1)
                raise ConnectorFetchError(
                    f"CISA KEV catalog request failed ({reason}) after {attempt + 1} attempt(s).",
                    reason=reason,
                ) from None

    def fetch(self):
        """Explicitly enabled, read-only live fetch from the official JSON URL only."""
        if self.fixture_mode:
            raise ConnectorValidationError(
                "Fixture mode does not perform HTTP fetches; load a local fixture document."
            )
        if not self.live_mode:
            raise ConnectorValidationError(
                "Live fetching is not enabled for this connector; pass live=True explicitly."
            )
        if not getattr(settings, "FEED_LIVE_ENABLED", True):
            raise ConnectorFetchError(
                "Live feed fetching is disabled by server configuration.",
                reason="live_disabled",
            )
        return self._fetch_json()

    def validate_document(self, payload):
        if not isinstance(payload, dict):
            raise ConnectorValidationError("CISA KEV payload must be a JSON object.")
        if "vulnerabilities" not in payload or not isinstance(payload["vulnerabilities"], list):
            raise ConnectorValidationError(
                "CISA KEV payload must contain a 'vulnerabilities' list."
            )
        catalog_version = payload.get("catalogVersion")
        if not isinstance(catalog_version, str) or not catalog_version.strip():
            raise ConnectorValidationError(
                "CISA KEV payload must include a non-empty 'catalogVersion' string."
            )
        try:
            date_released = _parse_date(payload.get("dateReleased"), "dateReleased")
        except ValueError as exc:
            raise ConnectorValidationError(str(exc)) from exc
        self.date_released = date_released
        declared_count = payload.get("count")
        if declared_count is not None:
            if isinstance(declared_count, bool) or not isinstance(declared_count, int) or declared_count < 0:
                raise ConnectorValidationError("'count' must be a non-negative integer.")
            if declared_count != len(payload["vulnerabilities"]):
                raise ConnectorValidationError(
                    f"Declared count ({declared_count}) does not match "
                    f"vulnerabilities length ({len(payload['vulnerabilities'])})."
                )
        return {
            "catalog_version": sanitize_error_summary(catalog_version.strip())[:100],
            "date_released": date_released.isoformat() if date_released else "",
            "declared_count": declared_count,
            "fixture": self.fixture_mode,
        }

    def extract_records(self, payload):
        return payload["vulnerabilities"]

    def normalize_record(self, item):
        if not isinstance(item, dict):
            raise ValueError("Vulnerability entry must be a JSON object.")
        cve_id = normalize_cve_id(item.get("cveID"))
        marker = FIXTURE_MARKER if self.fixture_mode else ""

        fields = {"source": self.source_name}
        for source_key, field_name in (
            ("vendorProject", "vendor_project"),
            ("product", "product"),
            ("vulnerabilityName", "vulnerability_name"),
            ("shortDescription", "vulnerability_description"),
            ("requiredAction", "required_action"),
            ("notes", "notes"),
        ):
            field_marker = marker if field_name in (
                "vulnerability_description",
                "required_action",
                "notes",
            ) else ""
            text = _clean_text(
                item, source_key, TEXT_LIMITS[source_key], marker=field_marker
            )
            if text is not None:
                fields[field_name] = text

        date_added = _parse_date(item.get("dateAdded"), "dateAdded")
        due_date = _parse_date(item.get("dueDate"), "dueDate")
        if date_added is not None:
            fields["date_added"] = date_added
        if due_date is not None:
            fields["due_date"] = due_date

        raw_use = item.get("knownRansomwareCampaignUse", "")
        if raw_use is None:
            raw_use = ""
        if not isinstance(raw_use, str):
            raise ValueError("knownRansomwareCampaignUse must be a string.")
        mapped_use = RANSOMWARE_USE_MAP.get(raw_use.strip().lower())
        if mapped_use is None:
            raise ValueError(f"Unsupported knownRansomwareCampaignUse value: {raw_use.strip()[:50]}")
        fields["known_ransomware_campaign_use"] = mapped_use

        # Allowlisted safe metadata only (no unrestricted raw response storage).
        raw_metadata = {}
        if self.fixture_mode:
            raw_metadata["fixture"] = True
        safe_cwes = _extract_cwes(item)
        if safe_cwes:
            raw_metadata["cwes"] = safe_cwes
        triage = _clean_text(item, "forensicTriage", TEXT_LIMITS["forensicTriage"])
        if triage is not None:
            raw_metadata["forensicTriage"] = triage
        fields["raw_metadata"] = raw_metadata

        source_first_seen = (
            datetime(date_added.year, date_added.month, date_added.day, tzinfo=timezone.utc)
            if date_added is not None
            else None
        )
        source_last_seen = (
            datetime(
                self.date_released.year,
                self.date_released.month,
                self.date_released.day,
                tzinfo=timezone.utc,
            )
            if self.date_released is not None
            else source_first_seen
        )
        if source_first_seen is not None:
            fields["source_first_seen"] = source_first_seen
        if source_last_seen is not None:
            fields["source_last_seen"] = source_last_seen

        separator = "/" if self.fixture_mode else "#"
        provenance_url = f"{self.provenance_url_base}{separator}{cve_id}"
        fields["source_reference_url"] = provenance_url

        return NormalizedRecord(
            external_id=cve_id,
            external_type="cve",
            fields=fields,
            raw_metadata=raw_metadata,
            provenance_url=provenance_url,
            source_first_seen=source_first_seen,
            source_last_seen=source_last_seen,
            data_classification=self.data_classification,
        )
