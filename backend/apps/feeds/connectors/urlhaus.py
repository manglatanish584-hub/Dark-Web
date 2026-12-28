"""URLhaus recent-URLs connector (fixture mode and explicit read-only live mode).

Selected official live operation (only URL this connector will ever request):
GET https://urlhaus-api.abuse.ch/v1/urls/recent/limit/<N>/
with the required `Auth-Key` HTTP header.

Default limit is 25 and the hard maximum is 100 recent additions (well below
the documented API maximum of 1000) to respect abuse.ch fair-use principles and
avoid bulk harvesting. Only recent additions from the past 3 days are returned;
this connector does not implement unrestricted historical collection, payload
downloads, malware batches, or any other URLhaus endpoint.

Safety contract:
- Three distinct modes: `fixture` (local whitelisted JSON only), `parse_only`
  (document parsing only, no HTTP), and `live` (explicitly enabled read-only
  GET using stdlib urllib with strict limits).
- No redirects, no arbitrary client URLs, no client-supplied headers or keys.
- `URLHAUS_AUTH_KEY` is read from the server environment only at fetch time,
  never stored on the connector, logged, serialized, or included in errors.
- Only an allowlist of safe metadata fields is retained; `reporter`,
  `payloads`, download links, and unknown fields are discarded.
- No URL, payload, or downloaded file is visited or executed.
- Fixture mode labels every record `simulated` with a test-only source name,
  example.invalid provenance URL, and explicit [TEST FIXTURE] markers.
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.utils import timezone as django_timezone

from apps.common import DataClassification

from ..models import (
    ExternalIndicatorType,
    sanitize_error_summary,
    sanitize_raw_metadata,
)
from .base import (
    BaseFeedConnector,
    ConnectorFetchError,
    ConnectorValidationError,
    NormalizedRecord,
)

logger = logging.getLogger(__name__)

AUTH_KEY_ENV_VAR = "URLHAUS_AUTH_KEY"
OFFICIAL_URLHAUS_RECENT_URL = "https://urlhaus-api.abuse.ch/v1/urls/recent/"
OFFICIAL_URLHAUS_RECENT_URL_BASE = "https://urlhaus-api.abuse.ch/v1/urls/recent/limit/"
LIVE_PROVENANCE_BASE = "https://urlhaus.abuse.ch/url/"
FIXTURE_PROVENANCE_BASE = "https://example.invalid/urlhaus-fixture/"
LIVE_SOURCE_NAME = "URLhaus"
FIXTURE_SOURCE_NAME = "URLhaus (test fixture)"
FIXTURE_MARKER = "[TEST FIXTURE - NOT A REAL URLHAUS RECORD] "
CONNECTOR_USER_AGENT = "DWTIS-URLhaus-Connector/1.0 (bounded read-only metadata)"

URLHAUS_DISCLAIMER = (
    "URLhaus lists externally reported malware URLs. A listing is not proof that "
    "any local system is compromised, nor does it attribute activity to any threat "
    "actor; analyst review is required."
)

DEFAULT_RECENT_LIMIT = 25
MAX_RECENT_LIMIT = 100
RETRYABLE_HTTP_STATUS = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_AFTER_SECONDS = 5.0
MAX_BACKOFF_SECONDS = 5.0
DEFAULT_HTTP_TIMEOUT_SECONDS = 15
DEFAULT_HTTP_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_HTTP_MAX_RETRIES = 2
DEFAULT_HTTP_BACKOFF_SECONDS = 1.0

MAX_URL_LENGTH = 255
MAX_TEXT_LENGTH = 200
MAX_TAG_LENGTH = 60
MAX_TAGS = 10
AUTH_KEY_PATTERN = re.compile(r"^[!-~]{8,256}$")
ALLOWED_URL_STATUS = frozenset({"online", "offline", "unknown"})
ALLOWED_THREAT = frozenset({"malware_download"})
ALLOWED_BLACKLIST_KEYS = frozenset({"surbl", "spamhaus_dbl"})
CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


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
    """Refuse redirects so only the exact official URLhaus URL is ever contacted."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _clean_text(value, max_length):
    """Return bounded, control-character-free text or None."""
    if not isinstance(value, str):
        return None
    cleaned = CONTROL_CHARS_PATTERN.sub(" ", " ".join(value.split()))[:max_length].strip()
    return cleaned or None


def _parse_utc_timestamp(value, field_name="date_added"):
    """Parse documented URLhaus 'YYYY-MM-DD HH:MM:SS UTC' or ISO UTC timestamps."""
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a UTC timestamp string.")
    text = " ".join(value.split())
    if text.upper().endswith(" UTC"):
        text = text[:-4].strip()
    elif text.endswith("Z") or text.endswith("z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid UTC timestamp.") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_url(value):
    """Normalize and validate a URLhaus URL into a canonical http(s) URL."""
    if not isinstance(value, str):
        raise ValueError("url must be a string.")
    original = value.strip()
    if not original:
        raise ValueError("url is required.")
    parts = urlsplit(original)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError("Only http and https URL schemes are supported.")
    if "@" in parts.netloc or parts.username or parts.password:
        raise ValueError("URLs containing credentials are not allowed.")
    try:
        hostname = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise ValueError("URL has an invalid host or port.") from exc
    if not hostname:
        raise ValueError("URL must include a host.")
    host = hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = host
    is_default_port = (scheme == "http" and port == 80) or (
        scheme == "https" and port == 443
    )
    if port is not None and not is_default_port:
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    normalized = urlunsplit((scheme, netloc, path, parts.query, ""))
    if len(normalized) > MAX_URL_LENGTH:
        raise ValueError("url exceeds 255 characters after normalization.")
    try:
        URLValidator(schemes=["http", "https"])(normalized)
    except DjangoValidationError as exc:
        raise ValueError("Enter a valid http or https URL.") from exc
    return normalized


def _validate_provenance_url(value, *, fixture_mode):
    """Require an exact allowlisted URLhaus entry reference (never arbitrary links)."""
    if not isinstance(value, str):
        raise ValueError("urlhaus_reference is required.")
    reference = value.strip()
    base = FIXTURE_PROVENANCE_BASE if fixture_mode else LIVE_PROVENANCE_BASE
    expected_host = "example.invalid" if fixture_mode else "urlhaus.abuse.ch"
    if not reference.startswith(base):
        raise ValueError("urlhaus_reference must be a valid URLhaus entry link.")
    suffix = reference[len(base) :]
    if not re.fullmatch(r"[1-9]\d*/?", suffix):
        raise ValueError("urlhaus_reference must be a valid URLhaus entry link.")
    parsed = urlsplit(reference)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != expected_host:
        raise ValueError("urlhaus_reference must use the expected URLhaus host.")
    if parsed.query or parsed.fragment or len(reference) > 500:
        raise ValueError("urlhaus_reference must be a plain URLhaus entry link.")
    return reference


def _extract_tags(item):
    raw = item.get("tags")
    if not isinstance(raw, list):
        return None
    tags = []
    for value in raw[:MAX_TAGS]:
        text = _clean_text(value, MAX_TAG_LENGTH)
        if text and text not in tags:
            tags.append(text)
    return tags or None


def _extract_blacklists(item):
    raw = item.get("blacklists")
    if not isinstance(raw, dict):
        return None
    safe = {}
    for key, value in raw.items():
        if key in ALLOWED_BLACKLIST_KEYS:
            text = _clean_text(value, MAX_TAG_LENGTH)
            if text:
                safe[key] = text
    return safe or None


def _parse_larted(item):
    raw = item.get("larted")
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
    return None


class URLhausConnector(BaseFeedConnector):
    """Normalize a documented URLhaus recent-URLs response into URL indicators."""

    source_slug = "urlhaus"
    default_max_records = 25

    def __init__(
        self,
        *,
        fixture=False,
        live=False,
        max_records=None,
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
        self.source_name = FIXTURE_SOURCE_NAME if fixture else LIVE_SOURCE_NAME
        self.data_classification = (
            DataClassification.SIMULATED if fixture else DataClassification.PUBLIC
        )
        try:
            requested_limit = int(max_records) if max_records is not None else DEFAULT_RECENT_LIMIT
        except (TypeError, ValueError) as exc:
            raise ConnectorValidationError("max_records must be an integer.") from exc
        self.request_limit = max(1, min(requested_limit, MAX_RECENT_LIMIT))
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
        self.source_url = (
            f"{OFFICIAL_URLHAUS_RECENT_URL_BASE}{self.request_limit}/" if self.live_mode else ""
        )
        self.http_status = None
        self.attempts = 0
        self.query_status = ""

    @property
    def auth_key_configured(self):
        """Boolean-only credential status (never exposes the key)."""
        return bool((os.environ.get(AUTH_KEY_ENV_VAR) or "").strip())

    def _backoff_delay(self, attempt, retry_after=None):
        delay = min(self.backoff_seconds * (2**attempt), MAX_BACKOFF_SECONDS)
        if retry_after is not None:
            try:
                delay = max(delay, min(float(str(retry_after).strip()), MAX_RETRY_AFTER_SECONDS))
            except (TypeError, ValueError):
                pass
        return min(max(delay, 0), MAX_RETRY_AFTER_SECONDS)

    def _fetch_json(self, auth_key):
        """Bounded read-only GET of the official recent-URLs endpoint."""
        opener = urllib.request.build_opener(_NoRedirectHandler())
        headers = {
            "Accept": "application/json",
            "User-Agent": CONNECTOR_USER_AGENT,
            "Auth-Key": auth_key,
        }
        for attempt in range(self.max_retries + 1):
            self.attempts = attempt + 1
            request = urllib.request.Request(self.source_url, headers=headers, method="GET")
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
                        "URLhaus upstream HTTP %s (attempt %s/%s); retrying after bounded backoff.",
                        code,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                    time.sleep(delay)
                    continue
                reason = "rate_limited" if code == 429 else "http_error"
                logger.warning(
                    "URLhaus upstream HTTP %s after %s attempt(s).", code, attempt + 1
                )
                detail = (
                    "URLhaus API rejected the configured Auth-Key"
                    if code in (401, 403)
                    else "URLhaus API returned"
                )
                raise ConnectorFetchError(
                    f"{detail} HTTP {code} after {attempt + 1} attempt(s).",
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
                        "URLhaus upstream %s (attempt %s/%s); retrying after bounded backoff.",
                        reason,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                    time.sleep(delay)
                    continue
                logger.warning("URLhaus upstream %s after %s attempt(s).", reason, attempt + 1)
                raise ConnectorFetchError(
                    f"URLhaus API request failed ({reason}) after {attempt + 1} attempt(s).",
                    reason=reason,
                ) from None

    def fetch(self):
        """Explicitly enabled, read-only live fetch from the bounded official URL only."""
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
        auth_key = (os.environ.get(AUTH_KEY_ENV_VAR) or "").strip()
        if not auth_key:
            raise ConnectorFetchError(
                f"URLhaus Auth-Key is not configured; set {AUTH_KEY_ENV_VAR} in the server environment.",
                reason="missing_auth_key",
            )
        if not AUTH_KEY_PATTERN.fullmatch(auth_key):
            raise ConnectorFetchError(
                "URLhaus Auth-Key format is invalid; check the server environment configuration.",
                reason="invalid_auth_key",
            )
        return self._fetch_json(auth_key)

    def validate_document(self, payload):
        if not isinstance(payload, dict):
            raise ConnectorValidationError("URLhaus payload must be a JSON object.")
        status = payload.get("query_status")
        if not isinstance(status, str) or not status.strip():
            raise ConnectorValidationError("URLhaus payload must include a 'query_status' string.")
        status = status.strip()
        if status not in ("ok", "no_results"):
            safe_status = sanitize_error_summary(status)[:60]
            raise ConnectorValidationError(
                f"Unexpected URLhaus query_status: {safe_status}."
            )
        urls = payload.get("urls", [])
        if status == "ok" and not isinstance(urls, list):
            raise ConnectorValidationError("URLhaus payload must contain a 'urls' list.")
        if status == "no_results" and urls not in ([], None):
            raise ConnectorValidationError("URLhaus 'no_results' payload must not contain URLs.")
        self.query_status = status
        return {
            "catalog_version": "",
            "date_released": "",
            "declared_count": len(urls or []),
            "query_status": status,
            "fixture": self.fixture_mode,
        }

    def extract_records(self, payload):
        return payload.get("urls") or []

    def normalize_record(self, item):
        if not isinstance(item, dict):
            raise ValueError("URLhaus entry must be a JSON object.")
        original_url = item.get("url")
        normalized_url = normalize_url(original_url)
        provenance_url = _validate_provenance_url(
            item.get("urlhaus_reference"), fixture_mode=self.fixture_mode
        )
        date_added = _parse_utc_timestamp(item.get("date_added"), "date_added")

        raw_metadata = {}
        if self.fixture_mode:
            raw_metadata["fixture"] = True
        raw_metadata["original_url"] = _clean_text(original_url, MAX_URL_LENGTH)
        urlhaus_id = _clean_text(item.get("id"), 20)
        if urlhaus_id and urlhaus_id.isdigit():
            raw_metadata["urlhaus_id"] = urlhaus_id
        url_status = _clean_text(item.get("url_status"), MAX_TEXT_LENGTH)
        if url_status and url_status.lower() in ALLOWED_URL_STATUS:
            raw_metadata["url_status"] = url_status.lower()
        host = _clean_text(item.get("host"), MAX_TEXT_LENGTH)
        if host:
            raw_metadata["host"] = host
        threat = _clean_text(item.get("threat"), MAX_TEXT_LENGTH)
        if threat and threat.lower() in ALLOWED_THREAT:
            raw_metadata["threat"] = threat.lower()
        tags = _extract_tags(item)
        if tags:
            raw_metadata["tags"] = tags
        blacklists = _extract_blacklists(item)
        if blacklists:
            raw_metadata["blacklists"] = blacklists
        larted = _parse_larted(item)
        if larted is not None:
            raw_metadata["larted"] = larted
        raw_metadata = sanitize_raw_metadata(raw_metadata)

        fields = {
            "source": self.source_name,
            "provenance_url": provenance_url,
            "raw_metadata": raw_metadata,
        }
        return NormalizedRecord(
            external_id=normalized_url,
            external_type=ExternalIndicatorType.URL,
            fields=fields,
            raw_metadata=raw_metadata,
            provenance_url=provenance_url,
            source_first_seen=date_added,
            source_last_seen=date_added,
            data_classification=self.data_classification,
        )
