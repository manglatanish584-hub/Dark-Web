"""Shared connector contract for public feed integrations.

Connectors are pure parsers/normalizers (plus an explicitly enabled, read-only
fetch in live mode): they never write to the database and return plain
normalized records plus bounded error information for the ingestion service.
"""

from dataclasses import dataclass, field
from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.common import DataClassification

from ..models import sanitize_error_summary


class ConnectorValidationError(ValueError):
    """Raised for structural/document-level validation failures."""


class ConnectorFetchError(ConnectorValidationError):
    """Raised for bounded HTTP/network/JSON retrieval failures.

    Messages are static or sanitized summaries; they never include headers,
    credentials, response bodies, or arbitrary client-supplied URLs.
    """

    def __init__(self, message, *, reason="fetch_failed"):
        super().__init__(message)
        self.reason = reason


@dataclass
class NormalizedRecord:
    """One normalized upstream record ready for the ingestion service."""

    external_id: str
    external_type: str
    fields: dict = field(default_factory=dict)
    raw_metadata: dict = field(default_factory=dict)
    provenance_url: str = ""
    source_first_seen: datetime | None = None
    source_last_seen: datetime | None = None
    data_classification: str = DataClassification.PUBLIC


@dataclass
class ConnectorResult:
    """Bounded parse outcome with per-record validation errors and fetch metadata."""

    records: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    notices: list = field(default_factory=list)
    skipped: int = 0
    catalog_version: str = ""
    date_released: str = ""
    declared_count: int | None = None
    fixture: bool = False
    mode: str = "parse_only"
    total_source_records: int = 0
    retrieved_at: str = ""
    source_url: str = ""
    http_status: int | None = None
    attempts: int = 0
    query_status: str = ""


class BaseFeedConnector:
    """Base interface: fetch (live only) -> validate_document -> extract_records -> normalize_record."""

    source_slug = ""
    default_max_records = 500
    fixture_mode = False
    mode = "parse_only"

    def __init__(self, *, max_records=None):
        configured = max_records or getattr(settings, "FEED_MAX_RECORDS_PER_RUN", self.default_max_records)
        try:
            self.max_records = max(1, min(int(configured), 5000))
        except (TypeError, ValueError) as exc:
            raise ConnectorValidationError("FEED_MAX_RECORDS_PER_RUN must be an integer.") from exc

    def fetch(self):
        raise NotImplementedError(
            "Base connectors do not perform network I/O; use an explicitly enabled live connector."
        )

    def validate_document(self, payload):
        raise NotImplementedError

    def extract_records(self, payload):
        raise NotImplementedError

    def normalize_record(self, item):
        raise NotImplementedError

    def parse(self, payload):
        """Validate a document and normalize at most `max_records` unique records."""
        metadata = self.validate_document(payload)
        items = self.extract_records(payload)
        result = ConnectorResult(
            catalog_version=metadata.get("catalog_version", ""),
            date_released=metadata.get("date_released", ""),
            declared_count=metadata.get("declared_count"),
            fixture=self.fixture_mode,
            mode=self.mode,
            total_source_records=len(items),
            retrieved_at=getattr(self, "retrieved_at", None) or "",
            source_url=getattr(self, "source_url", ""),
            http_status=getattr(self, "http_status", None),
            attempts=getattr(self, "attempts", 0),
            query_status=metadata.get("query_status", ""),
        )
        seen_ids = set()
        for index, item in enumerate(items):
            if len(result.records) + len(result.errors) + result.skipped >= self.max_records:
                remaining = len(items) - index
                result.skipped += remaining
                result.notices.append(
                    f"Bounded processing: skipped {remaining} record(s) beyond max_records={self.max_records}."
                )
                break
            try:
                record = self.normalize_record(item)
            except (DjangoValidationError, ValueError, TypeError, KeyError, AttributeError) as exc:
                message = sanitize_error_summary(str(exc))[:200] or "Invalid record"
                result.errors.append(f"Record {index}: {message}")
                continue
            if record.external_id in seen_ids:
                result.skipped += 1
                result.notices.append(
                    f"Record {index}: duplicate external_id {record.external_id} in document."
                )
                continue
            seen_ids.add(record.external_id)
            result.records.append(record)
        return result
