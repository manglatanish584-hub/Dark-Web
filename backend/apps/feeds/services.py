"""Reusable fixture and explicitly enabled live feed ingestion services.

Fixture mode (`preview_feed_sync`, `execute_fixture_sync`) remains local-only
and backward compatible. Live mode (`preview_live_sync`, `execute_live_sync`)
performs a single bounded read-only GET through an explicitly enabled connector
(CISA KEV JSON catalog or URLhaus recent-URLs API). Preview performs zero
database writes.

CISA KEV writes `Vulnerability` plus provenance only. URLhaus writes normalized
`Indicator(indicator_type="url")` plus provenance; the URLhaus connector itself
creates no relationships, evidence, cases, or risk scoring changes, and never
claims that an imported URL proves local compromise.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.common import DataClassification
from apps.intelligence.models import Indicator, IndicatorType
from apps.notifications.models import NotificationSeverity, NotificationType
from apps.notifications.services import notify_users

from .connectors.base import ConnectorValidationError
from .connectors.cisa_kev import (
    CISAKEVConnector,
    FIXTURE_SOURCE_NAME,
    OFFICIAL_CISA_KEV_JSON_URL,
)
from .connectors.urlhaus import (
    AUTH_KEY_ENV_VAR,
    DEFAULT_RECENT_LIMIT,
    FIXTURE_MARKER,
    MAX_RECENT_LIMIT,
    OFFICIAL_URLHAUS_RECENT_URL_BASE,
    URLHAUS_DISCLAIMER,
    URLhausConnector,
)
from .models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    FeedSyncRun,
    FeedSyncRunMode,
    FeedSyncRunStatus,
    VULNERABILITY_DISCLAIMER,
    VULNERABILITY_IMPORTABLE_FIELDS,
    Vulnerability,
    sanitize_error_summary,
    sanitize_raw_metadata,
)

logger = logging.getLogger(__name__)

FIXTURE_DIR = Path(__file__).resolve().parent / "connectors" / "fixtures"
FIXTURES = {
    "cisa_kev_test_fixture": "cisa_kev_test_fixture.json",
    "cisa_kev_invalid_records_fixture": "cisa_kev_invalid_records_fixture.json",
    "cisa_kev_malformed_fixture": "cisa_kev_malformed_fixture.json",
}
URLHAUS_FIXTURES = {
    "urlhaus_test_fixture": "urlhaus_test_fixture.json",
    "urlhaus_invalid_records_fixture": "urlhaus_invalid_records_fixture.json",
    "urlhaus_malformed_fixture": "urlhaus_malformed_fixture.json",
}
DEFAULT_FIXTURE = "cisa_kev_test_fixture"
DEFAULT_URLHAUS_FIXTURE = "urlhaus_test_fixture"
SOURCE_FIXTURES = {
    "cisa-kev": FIXTURES,
    "urlhaus": URLHAUS_FIXTURES,
}
DEFAULT_FIXTURE_BY_SOURCE = {
    "cisa-kev": DEFAULT_FIXTURE,
    "urlhaus": DEFAULT_URLHAUS_FIXTURE,
}
URLHAUS_SOURCE_SLUG = "urlhaus"
SUPPORTED_FIXTURE_SOURCE_SLUG = "cisa-kev"
SUPPORTED_FIXTURE_SOURCE_SLUGS = tuple(SOURCE_FIXTURES)
SUPPORTED_LIVE_SOURCE_SLUG = "cisa-kev"
SUPPORTED_LIVE_SOURCE_SLUGS = ("cisa-kev", "urlhaus")
LIVE_MODE = FeedSyncRunMode.LIVE
FIXTURE_MODE = FeedSyncRunMode.FIXTURE


class ServiceValidationError(ValueError):
    """Input/source validation failure before ingestion starts."""


def default_fixture_for(feed_source):
    """Return the default whitelisted fixture name for a feed source."""
    return DEFAULT_FIXTURE_BY_SOURCE.get(feed_source.slug, DEFAULT_FIXTURE)


def urlhaus_live_url(max_records=None):
    """Return the bounded official recent-URLs URL for diagnostics (never fetched here)."""
    try:
        limit = int(max_records) if max_records is not None else DEFAULT_RECENT_LIMIT
    except (TypeError, ValueError):
        limit = DEFAULT_RECENT_LIMIT
    return f"{OFFICIAL_URLHAUS_RECENT_URL_BASE}{max(1, min(limit, MAX_RECENT_LIMIT))}/"


def auth_key_configured():
    """Boolean-only URLhaus credential status; never returns the secret."""
    return bool((os.environ.get(AUTH_KEY_ENV_VAR) or "").strip())


def load_fixture_payload(fixture_name=DEFAULT_FIXTURE, *, feed_source=None):
    """Load a whitelisted local fixture JSON document (no path traversal)."""
    if feed_source is not None:
        allowed = SOURCE_FIXTURES.get(feed_source.slug, {})
        unknown_message = (
            f"Unknown fixture '{fixture_name}' for source '{feed_source.slug}'. "
            f"Allowed: {', '.join(sorted(allowed)) or 'none'}."
        )
    else:
        allowed = FIXTURES
        unknown_message = (
            f"Unknown fixture '{fixture_name}'. Allowed: {', '.join(sorted(FIXTURES))}."
        )
    filename = allowed.get(fixture_name)
    if filename is None:
        raise ServiceValidationError(unknown_message)
    path = FIXTURE_DIR / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ServiceValidationError("Unable to read the local fixture document.") from exc


def _validate_source(feed_source, mode, *, fixture_name=None):
    if mode == LIVE_MODE:
        if feed_source.slug not in SUPPORTED_LIVE_SOURCE_SLUGS:
            raise ServiceValidationError(
                "Live fetching is implemented only for the 'cisa-kev' and 'urlhaus' sources."
            )
        if not getattr(settings, "FEED_LIVE_ENABLED", True):
            raise ServiceValidationError(
                "Live feed fetching is disabled by server configuration."
            )
    elif feed_source.slug not in SUPPORTED_FIXTURE_SOURCE_SLUGS:
        raise ServiceValidationError(
            "Fixture-based ingestion is implemented only for the 'cisa-kev' and 'urlhaus' sources."
        )
    elif fixture_name is not None and fixture_name not in SOURCE_FIXTURES.get(
        feed_source.slug, {}
    ):
        raise ServiceValidationError(
            f"Fixture '{fixture_name}' does not belong to source '{feed_source.slug}'."
        )


def _build_connector(
    feed_source, *, mode=FIXTURE_MODE, fixture_name=None, max_records=None
):
    effective_fixture = fixture_name or default_fixture_for(feed_source)
    _validate_source(
        feed_source, mode, fixture_name=effective_fixture if mode != LIVE_MODE else None
    )
    if feed_source.slug == URLHAUS_SOURCE_SLUG:
        if mode == LIVE_MODE:
            return URLhausConnector(live=True, max_records=max_records), None
        payload = load_fixture_payload(effective_fixture, feed_source=feed_source)
        return URLhausConnector(fixture=True, max_records=max_records), payload
    if mode == LIVE_MODE:
        return CISAKEVConnector(live=True, max_records=max_records), None
    payload = load_fixture_payload(effective_fixture, feed_source=feed_source)
    return CISAKEVConnector(fixture=True, max_records=max_records), payload


def _fetch_and_parse(connector, payload):
    if connector.live_mode:
        payload = connector.fetch()
    return connector.parse(payload)


def _safe_field_value(field_name, value):
    """Return a JSON-serializable preview value."""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, dict):
        try:
            return sanitize_raw_metadata(value)
        except DjangoValidationError:
            return {"[redacted]": True}
    return value


def _compute_vulnerability_update(vulnerability, record):
    """Return only safe source-derived changes; never overwrite analyst/provenance fields."""
    changes = {}
    for field_name in VULNERABILITY_IMPORTABLE_FIELDS:
        if field_name not in record.fields:
            continue
        new_value = record.fields[field_name]
        current_value = getattr(vulnerability, field_name)
        # Map a field only when present and valid; never blank out existing data.
        if new_value is None or new_value == "" or new_value == {} or new_value == []:
            continue
        if field_name == "source_last_seen":
            if current_value is not None and new_value <= current_value:
                continue
        elif field_name == "raw_metadata":
            merged = dict(current_value or {})
            merged.update(new_value)
            new_value = merged
            if new_value == current_value:
                continue
        elif new_value == current_value:
            continue
        changes[field_name] = new_value
    return changes


def _ref_defaults(feed_source, vulnerability, record):
    return {
        "external_type": ExternalIndicatorType.CVE,
        "vulnerability": vulnerability,
        "indicator": None,
        "provenance_url": record.provenance_url,
        "source_first_seen": record.source_first_seen,
        "source_last_seen": record.source_last_seen,
        "raw_metadata": sanitize_raw_metadata(record.fields.get("raw_metadata", {})),
    }


def _ref_changes(ref, defaults):
    return [
        key
        for key, value in defaults.items()
        if key != "indicator" and getattr(ref, key) != value
    ]


def _classification_conflict(existing, record):
    """Never let a live sync relabel a simulated fixture row (or vice versa)."""
    return existing is not None and existing.data_classification != record.data_classification


def _urlhaus_ref_is_fixture(ref):
    return bool((ref.raw_metadata or {}).get("fixture")) if ref is not None else False


def _urlhaus_classification_conflict(ref, record):
    """Never relabel an existing fixture-sourced URL via live sync (or vice versa)."""
    fixture_mode = record.data_classification == DataClassification.SIMULATED
    return ref is not None and _urlhaus_ref_is_fixture(ref) != fixture_mode


def _compute_indicator_update(indicator, record):
    """Only monotonic first_seen/last_seen date updates; never analyst-entered fields."""
    date = record.source_first_seen.date() if record.source_first_seen else None
    changes = {}
    if date is not None:
        if indicator.first_seen is None or date < indicator.first_seen:
            changes["first_seen"] = date
        if indicator.last_seen is None or date > indicator.last_seen:
            changes["last_seen"] = date
    return changes


def _urlhaus_ref_defaults(feed_source, indicator, record):
    return {
        "external_type": ExternalIndicatorType.URL,
        "indicator": indicator,
        "vulnerability": None,
        "provenance_url": record.provenance_url,
        "source_first_seen": record.source_first_seen,
        "source_last_seen": record.source_last_seen,
        "raw_metadata": sanitize_raw_metadata(record.fields.get("raw_metadata", {})),
    }


def _urlhaus_ref_changes(ref, defaults):
    return [
        key for key, value in defaults.items() if getattr(ref, key) != value
    ]


def _urlhaus_indicator_defaults(record):
    date = record.source_first_seen.date() if record.source_first_seen else None
    description = ""
    if record.data_classification == DataClassification.SIMULATED:
        description = (
            f"{FIXTURE_MARKER}Local URLhaus fixture URL; not real threat intelligence."
        )
    return {
        "indicator_type": IndicatorType.URL,
        "value": record.external_id,
        "description": description,
        "first_seen": date,
        "last_seen": date,
    }


def _empty_preview(feed_source, *, mode, fixture_name=None, errors=None, source_url=""):
    return {
        "source": feed_source.slug,
        "source_enabled": bool(feed_source.enabled),
        "mode": str(mode),
        "live": mode == LIVE_MODE,
        "fixture": fixture_name if mode == FIXTURE_MODE else None,
        "valid": False,
        "catalog_version": "",
        "date_released": "",
        "declared_count": None,
        "total_source_records": 0,
        "retrieved_at": "",
        "source_url": source_url,
        "http_status": None,
        "attempts": 0,
        "summary": {
            "records_fetched": 0,
            "records_created": 0,
            "records_updated": 0,
            "records_skipped": 0,
            "records_failed": 1,
            "total_source_records": 0,
            "valid_records": 0,
            "invalid_records": 1,
            "new_cves": 0,
            "existing_cves": 0,
            "records_requiring_updates": 0,
            "skipped_records": 0,
            "unchanged_records": 0,
        },
        "errors": [sanitize_error_summary(message) for message in (errors or [])],
        "notices": [],
        "to_create": [],
        "to_update": [],
        "unchanged": [],
        "disclaimer": VULNERABILITY_DISCLAIMER,
        "no_external_api_called": mode == FIXTURE_MODE,
    }


def _empty_urlhaus_preview(feed_source, *, mode, fixture_name=None, errors=None, source_url=""):
    return {
        "source": feed_source.slug,
        "source_enabled": bool(feed_source.enabled),
        "mode": str(mode),
        "live": mode == LIVE_MODE,
        "fixture": fixture_name if mode == FIXTURE_MODE else None,
        "valid": False,
        "query_status": "",
        "catalog_version": "",
        "date_released": "",
        "declared_count": None,
        "total_source_records": 0,
        "retrieved_at": "",
        "source_url": source_url,
        "http_status": None,
        "attempts": 0,
        "auth_key_configured": auth_key_configured(),
        "summary": {
            "records_fetched": 0,
            "records_created": 0,
            "records_updated": 0,
            "records_skipped": 0,
            "records_failed": 1,
            "total_source_records": 0,
            "valid_records": 0,
            "invalid_records": 1,
            "new_indicators": 0,
            "existing_indicators": 0,
            "records_requiring_updates": 0,
            "skipped_records": 0,
            "unchanged_records": 0,
        },
        "errors": [sanitize_error_summary(message) for message in (errors or [])],
        "notices": [],
        "to_create": [],
        "to_update": [],
        "unchanged": [],
        "disclaimer": URLHAUS_DISCLAIMER,
        "no_external_api_called": mode == FIXTURE_MODE,
    }


def _urlhaus_preview_result(
    feed_source, *, mode=FIXTURE_MODE, fixture_name=None, max_records=None
):
    """Read-only URLhaus preview; performs SELECT queries only, never writes."""
    effective_fixture = fixture_name or default_fixture_for(feed_source)
    live_source_url = urlhaus_live_url(max_records)
    try:
        connector, payload = _build_connector(
            feed_source,
            mode=mode,
            fixture_name=effective_fixture,
            max_records=max_records,
        )
        result = _fetch_and_parse(connector, payload)
    except (ServiceValidationError, ConnectorValidationError, ValueError, OSError) as exc:
        return _empty_urlhaus_preview(
            feed_source,
            mode=mode,
            fixture_name=effective_fixture,
            errors=[str(exc)],
            source_url=live_source_url if mode == LIVE_MODE else "",
        )

    to_create = []
    to_update = []
    unchanged = []
    notices = [sanitize_error_summary(message) for message in result.notices]
    existing_indicators = 0
    classification_skips = 0
    ref_conflicts = 0

    for record in result.records:
        indicator = Indicator.objects.filter(
            value__iexact=record.external_id, indicator_type=IndicatorType.URL
        ).first()
        ref = ExternalIndicatorRef.objects.filter(
            feed_source=feed_source, external_id=record.external_id
        ).first()
        safe_fields = {
            key: _safe_field_value(key, value) for key, value in record.fields.items()
        }
        entry = {
            "external_id": record.external_id,
            "external_type": record.external_type,
            "indicator_value": record.external_id,
            "source": record.fields.get("source", ""),
            "data_classification": record.data_classification,
            "provenance_url": record.provenance_url,
            "fields": safe_fields,
            "existing_indicator": indicator is not None,
            "existing_provenance_ref": ref is not None,
        }
        if indicator is not None:
            existing_indicators += 1
        if indicator is None:
            to_create.append(entry)
            continue
        if _urlhaus_classification_conflict(ref, record):
            classification_skips += 1
            notices.append(
                f"URL {record.external_id}: existing provenance classification "
                "preserved; classification differs from source mode."
            )
            continue
        if ref is not None and ref.vulnerability_id is not None:
            ref_conflicts += 1
            notices.append(
                f"URL {record.external_id}: provenance ref linked to a Vulnerability; "
                "ref will not be overwritten."
            )
            continue
        changes = _compute_indicator_update(indicator, record)
        ref_dirty = ref is None or bool(
            _urlhaus_ref_changes(ref, _urlhaus_ref_defaults(feed_source, indicator, record))
        )
        if changes or ref_dirty:
            entry["changed_fields"] = sorted(changes.keys())
            to_update.append(entry)
        else:
            unchanged.append(entry)

    skipped_records = result.skipped + classification_skips
    return {
        "source": feed_source.slug,
        "source_enabled": bool(feed_source.enabled),
        "mode": result.mode,
        "live": mode == LIVE_MODE,
        "fixture": effective_fixture if mode == FIXTURE_MODE else None,
        "valid": True,
        "query_status": result.query_status,
        "catalog_version": "",
        "date_released": "",
        "declared_count": result.declared_count,
        "total_source_records": result.total_source_records,
        "retrieved_at": result.retrieved_at,
        "source_url": result.source_url,
        "http_status": result.http_status,
        "attempts": result.attempts,
        "auth_key_configured": auth_key_configured(),
        "summary": {
            "records_fetched": len(result.records),
            "records_created": len(to_create),
            "records_updated": len(to_update),
            "records_skipped": skipped_records,
            "records_failed": len(result.errors) + ref_conflicts,
            "total_source_records": result.total_source_records,
            "valid_records": len(result.records),
            "invalid_records": len(result.errors),
            "new_indicators": len(to_create),
            "existing_indicators": existing_indicators,
            "records_requiring_updates": len(to_update),
            "skipped_records": skipped_records,
            "unchanged_records": len(unchanged),
        },
        "errors": [sanitize_error_summary(message) for message in result.errors],
        "notices": notices,
        "to_create": to_create,
        "to_update": to_update,
        "unchanged": unchanged,
        "disclaimer": URLHAUS_DISCLAIMER,
        "no_external_api_called": mode == FIXTURE_MODE,
    }


def _preview_result(feed_source, *, mode=FIXTURE_MODE, fixture_name=None, max_records=None):
    """Read-only preview; performs SELECT queries only, never writes to the DB."""
    if feed_source.slug == URLHAUS_SOURCE_SLUG:
        return _urlhaus_preview_result(
            feed_source, mode=mode, fixture_name=fixture_name, max_records=max_records
        )
    return _cisa_preview_result(
        feed_source, mode=mode, fixture_name=fixture_name, max_records=max_records
    )


def _cisa_preview_result(
    feed_source, *, mode=FIXTURE_MODE, fixture_name=None, max_records=None
):
    """CISA KEV read-only preview (unchanged Step 2/3 behavior)."""
    effective_fixture = fixture_name or DEFAULT_FIXTURE
    try:
        connector, payload = _build_connector(
            feed_source, mode=mode, fixture_name=effective_fixture, max_records=max_records
        )
        result = _fetch_and_parse(connector, payload)
    except (ServiceValidationError, ConnectorValidationError, ValueError, OSError) as exc:
        return _empty_preview(
            feed_source,
            mode=mode,
            fixture_name=effective_fixture,
            errors=[str(exc)],
            source_url=OFFICIAL_CISA_KEV_JSON_URL if mode == LIVE_MODE else "",
        )

    to_create = []
    to_update = []
    unchanged = []
    notices = [sanitize_error_summary(message) for message in result.notices]
    existing_cves = 0
    classification_skips = 0
    ref_conflicts = 0

    for record in result.records:
        existing = Vulnerability.objects.filter(cve_id=record.external_id).first()
        ref = ExternalIndicatorRef.objects.filter(
            feed_source=feed_source, external_id=record.external_id
        ).first()
        safe_fields = {
            key: _safe_field_value(key, value) for key, value in record.fields.items()
        }
        entry = {
            "cve_id": record.external_id,
            "external_id": record.external_id,
            "external_type": record.external_type,
            "source": record.fields.get("source", ""),
            "data_classification": record.data_classification,
            "provenance_url": record.provenance_url,
            "fields": safe_fields,
            "existing_vulnerability": existing is not None,
            "existing_provenance_ref": ref is not None,
        }
        if existing is not None:
            existing_cves += 1
        if existing is None:
            to_create.append(entry)
            continue
        if _classification_conflict(existing, record):
            classification_skips += 1
            notices.append(
                f"CVE {record.external_id}: existing {existing.data_classification} record "
                "preserved; classification differs from source mode."
            )
            continue
        if ref is not None and ref.indicator_id is not None:
            ref_conflicts += 1
            notices.append(
                f"CVE {record.external_id}: provenance ref linked to an Indicator; "
                "ref will not be overwritten."
            )
            continue
        changes = _compute_vulnerability_update(existing, record)
        ref_dirty = ref is None or bool(_ref_changes(ref, _ref_defaults(feed_source, existing, record)))
        if changes or ref_dirty:
            entry["changed_fields"] = sorted(changes.keys())
            to_update.append(entry)
        else:
            unchanged.append(entry)

    skipped_records = result.skipped + classification_skips
    return {
        "source": feed_source.slug,
        "source_enabled": bool(feed_source.enabled),
        "mode": result.mode,
        "live": mode == LIVE_MODE,
        "fixture": effective_fixture if mode == FIXTURE_MODE else None,
        "valid": True,
        "catalog_version": result.catalog_version,
        "date_released": result.date_released,
        "declared_count": result.declared_count,
        "total_source_records": result.total_source_records,
        "retrieved_at": result.retrieved_at,
        "source_url": result.source_url,
        "http_status": result.http_status,
        "attempts": result.attempts,
        "summary": {
            "records_fetched": len(result.records),
            "records_created": len(to_create),
            "records_updated": len(to_update),
            "records_skipped": skipped_records,
            "records_failed": len(result.errors) + ref_conflicts,
            "total_source_records": result.total_source_records,
            "valid_records": len(result.records),
            "invalid_records": len(result.errors),
            "new_cves": len(to_create),
            "existing_cves": existing_cves,
            "records_requiring_updates": len(to_update),
            "skipped_records": skipped_records,
            "unchanged_records": len(unchanged),
        },
        "errors": [sanitize_error_summary(message) for message in result.errors],
        "notices": notices,
        "to_create": to_create,
        "to_update": to_update,
        "unchanged": unchanged,
        "disclaimer": VULNERABILITY_DISCLAIMER,
        "no_external_api_called": mode == FIXTURE_MODE,
    }


def preview_feed_sync(feed_source, *, fixture_name=None, max_records=None):
    """Validate a source-scoped fixture and preview creates/updates without DB writes."""
    return _preview_result(
        feed_source, mode=FIXTURE_MODE, fixture_name=fixture_name, max_records=max_records
    )


def preview_live_sync(feed_source, *, max_records=None):
    """Fetch the explicitly enabled official feed and preview without any DB writes."""
    return _preview_result(feed_source, mode=LIVE_MODE, max_records=max_records)


def _notify_failed_run(run):
    """Alert active staff on a failed sync with a source-scoped dedupe key."""
    summary = sanitize_error_summary(run.error_summary) or "Unknown sync failure."
    recipients = get_user_model().objects.filter(is_active=True, is_staff=True)
    live = run.mode == LIVE_MODE
    if live:
        label = f"Live {run.feed_source.name}"
        tail = (
            "(Official CISA JSON catalog; no database records were changed.)"
            if run.feed_source.slug == "cisa-kev"
            else "(Bounded official URLhaus recent-URLs API; no database records were changed.)"
        )
    else:
        label = "Fixture"
        tail = "(No external feed was contacted.)"
    message = f"{label} sync for {run.feed_source.name} failed: {summary} {tail}"
    notify_users(
        recipients,
        title="Feed sync failed",
        message=message,
        alert_type=NotificationType.SYSTEM,
        severity=NotificationSeverity.MEDIUM,
        dedupe_key=f"feed-sync-failed:{run.feed_source.slug}:{run.pk}",
    )


def _empty_counters():
    return {
        "records_fetched": 0,
        "records_created": 0,
        "records_updated": 0,
        "records_skipped": 0,
        "records_failed": 0,
    }


def _final_sync_status(counters, error_messages):
    if error_messages:
        return (
            FeedSyncRunStatus.PARTIAL
            if counters["records_created"] + counters["records_updated"] > 0
            else FeedSyncRunStatus.FAILED
        )
    return FeedSyncRunStatus.SUCCESS


def _begin_sync_run(feed_source, *, mode, triggered_by, run):
    if not feed_source.enabled:
        raise ServiceValidationError(
            "This feed source is disabled; enable it before executing a sync."
        )
    if run is not None:
        if run.feed_source_id != feed_source.pk:
            raise ServiceValidationError("Pending run does not belong to this feed source.")
        if run.status != FeedSyncRunStatus.PENDING or run.started_at or run.finished_at:
            raise ServiceValidationError("Only a pending sync run can be executed.")
        if run.triggered_by_id is None and triggered_by is not None:
            run.triggered_by = triggered_by
    else:
        run = FeedSyncRun.objects.create(
            feed_source=feed_source,
            status=FeedSyncRunStatus.PENDING,
            mode=mode,
            triggered_by=triggered_by,
        )

    run.status = FeedSyncRunStatus.RUNNING
    run.mode = mode
    run.started_at = timezone.now()
    run.full_clean()
    run.save(update_fields=["status", "mode", "started_at", "triggered_by"])
    return run


def _finish_sync_run(feed_source, run, *, status, counters, errors):
    run.status = status
    run.finished_at = timezone.now()
    run.error_summary = sanitize_error_summary(" | ".join(errors))
    for key, value in counters.items():
        setattr(run, key, value)
    run.full_clean()
    run.save()
    if status in (FeedSyncRunStatus.SUCCESS, FeedSyncRunStatus.PARTIAL):
        feed_source.last_synced_at = run.finished_at
        feed_source.save(update_fields=["last_synced_at", "updated_at"])
    if status == FeedSyncRunStatus.FAILED:
        _notify_failed_run(run)
    return run


def _execute_sync(
    feed_source,
    *,
    mode=FIXTURE_MODE,
    triggered_by=None,
    fixture_name=None,
    run=None,
    max_records=None,
):
    """Dispatch execution to the source-specific ingestion service."""
    if feed_source.slug == URLHAUS_SOURCE_SLUG:
        return _execute_urlhaus_sync(
            feed_source,
            mode=mode,
            triggered_by=triggered_by,
            fixture_name=fixture_name,
            run=run,
            max_records=max_records,
        )
    return _execute_cisa_sync(
        feed_source,
        mode=mode,
        triggered_by=triggered_by,
        fixture_name=fixture_name,
        run=run,
        max_records=max_records,
    )


def _execute_cisa_sync(
    feed_source,
    *,
    mode=FIXTURE_MODE,
    triggered_by=None,
    fixture_name=None,
    run=None,
    max_records=None,
):
    """Execute a CISA KEV fixture or explicit live sync with accurate counters."""
    effective_fixture = fixture_name or DEFAULT_FIXTURE
    run = _begin_sync_run(feed_source, mode=mode, triggered_by=triggered_by, run=run)
    counters = _empty_counters()
    error_messages = []

    try:
        connector, payload = _build_connector(
            feed_source, mode=mode, fixture_name=effective_fixture, max_records=max_records
        )
        result = _fetch_and_parse(connector, payload)
    except (ServiceValidationError, ConnectorValidationError, ValueError, OSError) as exc:
        error_messages.append(
            sanitize_error_summary(str(exc))
            or ("Invalid fixture document." if mode == FIXTURE_MODE else "Live catalog fetch failed.")
        )
        counters["records_failed"] = 1
        logger.error(
            "%s sync rejected for %s: %s",
            "Live" if mode == LIVE_MODE else "Fixture",
            feed_source.slug,
            error_messages[0],
        )
        return _finish_sync_run(
            feed_source,
            run,
            status=FeedSyncRunStatus.FAILED,
            counters=counters,
            errors=error_messages,
        )

    if result.retrieved_at:
        retrieved = parse_datetime(result.retrieved_at)
        if isinstance(retrieved, datetime):
            run.source_retrieved_at = retrieved

    counters["records_fetched"] = len(result.records)
    counters["records_skipped"] = result.skipped
    counters["records_failed"] = len(result.errors)
    error_messages.extend(result.errors)

    for record in result.records:
        # Counters are updated only after the per-record transaction commits so
        # they always match the persisted database state.
        created = False
        updated = False
        skipped = False
        failure = None
        try:
            with transaction.atomic():
                vulnerability = Vulnerability.objects.filter(
                    cve_id=record.external_id
                ).first()
                if vulnerability is None:
                    defaults = {
                        **record.fields,
                        "data_classification": record.data_classification,
                        "raw_metadata": sanitize_raw_metadata(
                            record.fields.get("raw_metadata", {})
                        ),
                    }
                    vulnerability = Vulnerability(cve_id=record.external_id, **defaults)
                    vulnerability.full_clean()
                    vulnerability.save()
                    created = True
                elif _classification_conflict(vulnerability, record):
                    skipped = True
                else:
                    changes = _compute_vulnerability_update(vulnerability, record)
                    if changes:
                        for key, value in changes.items():
                            setattr(vulnerability, key, value)
                        vulnerability.full_clean()
                        vulnerability.save(
                            update_fields=[*changes.keys(), "updated_at"]
                        )
                        updated = True

                if not skipped:
                    ref_defaults = _ref_defaults(feed_source, vulnerability, record)
                    ref = ExternalIndicatorRef.objects.filter(
                        feed_source=feed_source, external_id=record.external_id
                    ).first()
                    if ref is None:
                        ExternalIndicatorRef.objects.create(
                            feed_source=feed_source,
                            external_id=record.external_id,
                            **ref_defaults,
                            imported_at=timezone.now(),
                        )
                    elif ref.indicator_id is not None:
                        raise ValueError(
                            "Provenance ref is linked to an Indicator; not overwriting."
                        )
                    else:
                        changed = _ref_changes(ref, ref_defaults)
                        if changed:
                            for key in changed:
                                setattr(ref, key, ref_defaults[key])
                            ref.full_clean()
                            ref.save(update_fields=[*changed, "updated_at"])
        except (DjangoValidationError, IntegrityError, ValueError) as exc:
            # The per-record transaction rolled back; discard tentative flags.
            created = False
            updated = False
            skipped = False
            failure = f"CVE {record.external_id}: {sanitize_error_summary(str(exc))[:200]}"

        if created:
            counters["records_created"] += 1
        if updated:
            counters["records_updated"] += 1
        if skipped:
            counters["records_skipped"] += 1
        if failure is not None:
            counters["records_failed"] += 1
            error_messages.append(failure)

    status = _final_sync_status(counters, error_messages)
    return _finish_sync_run(
        feed_source, run, status=status, counters=counters, errors=error_messages
    )


def _execute_urlhaus_sync(
    feed_source,
    *,
    mode=FIXTURE_MODE,
    triggered_by=None,
    fixture_name=None,
    run=None,
    max_records=None,
):
    """Execute a URLhaus fixture or explicit live sync with accurate counters.

    All `Indicator`/provenance writes are transaction-safe per record. Existing
    analyst-entered `description` and `confidence_level` are never overwritten;
    only monotonic `first_seen`/`last_seen` updates are applied.
    """
    effective_fixture = fixture_name or default_fixture_for(feed_source)
    run = _begin_sync_run(feed_source, mode=mode, triggered_by=triggered_by, run=run)
    counters = _empty_counters()
    error_messages = []

    try:
        connector, payload = _build_connector(
            feed_source,
            mode=mode,
            fixture_name=effective_fixture,
            max_records=max_records,
        )
        result = _fetch_and_parse(connector, payload)
    except (ServiceValidationError, ConnectorValidationError, ValueError, OSError) as exc:
        error_messages.append(
            sanitize_error_summary(str(exc))
            or ("Invalid fixture document." if mode == FIXTURE_MODE else "Live feed fetch failed.")
        )
        counters["records_failed"] = 1
        logger.error(
            "%s sync rejected for %s: %s",
            "Live" if mode == LIVE_MODE else "Fixture",
            feed_source.slug,
            error_messages[0],
        )
        return _finish_sync_run(
            feed_source,
            run,
            status=FeedSyncRunStatus.FAILED,
            counters=counters,
            errors=error_messages,
        )

    if result.retrieved_at:
        retrieved = parse_datetime(result.retrieved_at)
        if isinstance(retrieved, datetime):
            run.source_retrieved_at = retrieved

    counters["records_fetched"] = len(result.records)
    counters["records_skipped"] = result.skipped
    counters["records_failed"] = len(result.errors)
    error_messages.extend(result.errors)

    for record in result.records:
        # Counters change only after the per-record transaction commits so they
        # always match persisted database state.
        created = False
        updated = False
        skipped = False
        failure = None
        try:
            with transaction.atomic():
                indicator = Indicator.objects.filter(
                    value__iexact=record.external_id, indicator_type=IndicatorType.URL
                ).first()
                ref = ExternalIndicatorRef.objects.filter(
                    feed_source=feed_source, external_id=record.external_id
                ).first()
                if indicator is None:
                    indicator = Indicator(**_urlhaus_indicator_defaults(record))
                    indicator.full_clean()
                    indicator.save()
                    created = True
                elif _urlhaus_classification_conflict(ref, record):
                    skipped = True
                else:
                    changes = _compute_indicator_update(indicator, record)
                    if changes:
                        for key, value in changes.items():
                            setattr(indicator, key, value)
                        indicator.full_clean()
                        indicator.save(update_fields=list(changes.keys()))
                        updated = True

                if not skipped:
                    ref_defaults = _urlhaus_ref_defaults(feed_source, indicator, record)
                    if ref is None:
                        ExternalIndicatorRef.objects.create(
                            feed_source=feed_source,
                            external_id=record.external_id,
                            **ref_defaults,
                            imported_at=timezone.now(),
                        )
                    elif ref.vulnerability_id is not None:
                        raise ValueError(
                            "Provenance ref is linked to a Vulnerability; not overwriting."
                        )
                    else:
                        changed = _urlhaus_ref_changes(ref, ref_defaults)
                        if changed:
                            for key in changed:
                                setattr(ref, key, ref_defaults[key])
                            ref.full_clean()
                            ref.save(update_fields=[*changed, "updated_at"])
        except (DjangoValidationError, IntegrityError, ValueError) as exc:
            created = False
            updated = False
            skipped = False
            failure = f"URL {record.external_id}: {sanitize_error_summary(str(exc))[:200]}"

        if created:
            counters["records_created"] += 1
        if updated:
            counters["records_updated"] += 1
        if skipped:
            counters["records_skipped"] += 1
        if failure is not None:
            counters["records_failed"] += 1
            error_messages.append(failure)

    status = _final_sync_status(counters, error_messages)
    return _finish_sync_run(
        feed_source, run, status=status, counters=counters, errors=error_messages
    )


def execute_fixture_sync(
    feed_source,
    *,
    triggered_by=None,
    fixture_name=None,
    run=None,
    max_records=None,
):
    """Execute a fixture-only sync and record accurate FeedSyncRun counters."""
    return _execute_sync(
        feed_source,
        mode=FIXTURE_MODE,
        triggered_by=triggered_by,
        fixture_name=fixture_name,
        run=run,
        max_records=max_records,
    )


def execute_live_sync(
    feed_source,
    *,
    triggered_by=None,
    run=None,
    max_records=None,
):
    """Execute an explicitly enabled live CISA KEV sync from the official JSON URL."""
    return _execute_sync(
        feed_source,
        mode=LIVE_MODE,
        triggered_by=triggered_by,
        run=run,
        max_records=max_records,
    )
