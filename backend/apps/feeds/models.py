"""Feed management foundation: source definitions, sync runs, provenance refs.

Stores configuration, sync history, provenance, and the separate CVE model.
Live CISA KEV integration is explicitly opt-in (staff + `mode="live"` +
enabled source); fixture ingestion remains available for local testing.

Provenance contract:
- Existing demo `Evidence` records keep `data_classification="simulated"` and
  are never overwritten.
- Public-import rows are labelled `public` and linked to their `FeedSource`
  via `ExternalIndicatorRef`; local fixture rows are `simulated`.
- `credential_env_var_name` stores the NAME of an environment variable only,
  never a secret value. `raw_metadata` and `error_summary` are sanitized and
  bounded so responses cannot contain credentials, payloads, or raw dumps.
"""

import json
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.common import DataClassification

ENV_VAR_NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
CVE_ID_PATTERN = re.compile(r"^CVE-(?:1999|20\d{2})-\d{4,12}$")
CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SENSITIVE_KEY_PATTERN = re.compile(
    r"(key|token|secret|password|passwd|auth|cookie|credential|payload|sample|malware|base64|binary)",
    re.IGNORECASE,
)
SECRET_VALUE_PATTERNS = [
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=!@#$%^&*-]{6,}"),
    re.compile(r"(?i)(auth-key\s*[:=]\s*)[^\s,;]{6,}"),
    re.compile(r"(?i)(x-otx-api-key\s*[:=]\s*)[^\s,;]{6,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password)\s*[:=]\s*)[^\s,;]{6,}"),
]

REDACTED = "[redacted]"
MAX_ERROR_SUMMARY_LENGTH = 1000
MAX_RAW_METADATA_BYTES = 8192
MAX_RAW_METADATA_KEYS = 40
MAX_RAW_METADATA_DEPTH = 4
MAX_RAW_METADATA_STRING = 500
MAX_RAW_METADATA_LIST = 20


def sanitize_error_summary(text):
    """Strip control characters, redact credential patterns, and bound length."""
    if not text:
        return ""
    cleaned = CONTROL_CHARS_PATTERN.sub(" ", str(text))
    for pattern in SECRET_VALUE_PATTERNS:
        cleaned = pattern.sub(lambda match: match.group(1) + REDACTED, cleaned)
    return cleaned.strip()[:MAX_ERROR_SUMMARY_LENGTH]


def _sanitize_scalar(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return CONTROL_CHARS_PATTERN.sub(" ", value)[:MAX_RAW_METADATA_STRING]
    return REDACTED


def _sanitize_mapping(mapping, depth):
    if depth > MAX_RAW_METADATA_DEPTH:
        return REDACTED
    sanitized = {}
    for index, (key, value) in enumerate(mapping.items()):
        if index >= MAX_RAW_METADATA_KEYS:
            sanitized["[truncated_keys]"] = True
            break
        key_str = str(key)[:100]
        if SENSITIVE_KEY_PATTERN.search(key_str):
            sanitized[key_str] = REDACTED
        elif isinstance(value, dict):
            sanitized[key_str] = _sanitize_mapping(value, depth + 1)
        elif isinstance(value, (list, tuple)):
            sanitized[key_str] = [
                _sanitize_mapping({"item": item}, depth + 1)["item"]
                if isinstance(item, dict)
                else _sanitize_scalar(item)
                for item in list(value)[:MAX_RAW_METADATA_LIST]
            ]
        else:
            sanitized[key_str] = _sanitize_scalar(value)
    if len(json.dumps(sanitized, ensure_ascii=False, default=str).encode("utf-8")) > MAX_RAW_METADATA_BYTES:
        return {"[truncated_payload]": True, "reason": "metadata_size_limit"}
    return sanitized


def sanitize_raw_metadata(value):
    """Return a bounded, flat-ish JSON object with sensitive fields redacted."""
    if value in (None, ""):
        return {}
    if not isinstance(value, dict):
        raise ValidationError({"raw_metadata": "raw_metadata must be a JSON object."})
    return _sanitize_mapping(value, 1)


def normalize_cve_id(value):
    """Normalize and validate a CVE identifier (e.g. 'cve-2024-12345' -> 'CVE-2024-12345')."""
    if value is None:
        raise ValidationError({"cve_id": "cve_id is required."})
    normalized = str(value).strip().upper()
    if not CVE_ID_PATTERN.fullmatch(normalized):
        raise ValidationError(
            {"cve_id": "Enter a valid CVE ID (e.g. CVE-2024-12345)."}
        )
    sequence = normalized.rsplit("-", 1)[1]
    if len(sequence) > 4 and sequence.startswith("0"):
        raise ValidationError(
            {"cve_id": "CVE sequence number must not have leading zeros."}
        )
    return normalized


class FeedSource(models.Model):
    """Configuration definition for an external public threat-intelligence feed.

    `enabled` controls whether this definition may be queued for sync; it does
    not activate any connector. Only the environment variable NAME is stored.
    """

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=60, unique=True)
    description = models.TextField(blank=True)
    enabled = models.BooleanField(default=False)
    authentication_required = models.BooleanField(default=False)
    credential_env_var_name = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Environment variable NAME only (never the secret value).",
    )
    sync_interval_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(5), MaxValueValidator(10080)],
        help_text="Optional conservative interval in minutes (5 to 10080).",
    )
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Feed source"
        verbose_name_plural = "Feed sources"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(authentication_required=True, credential_env_var_name=""),
                name="feed_source_auth_requires_env_var_name",
            ),
        ]

    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        self.credential_env_var_name = (self.credential_env_var_name or "").strip()
        if not self.name:
            raise ValidationError({"name": "name is required."})
        if self.authentication_required and not self.credential_env_var_name:
            raise ValidationError(
                {
                    "credential_env_var_name": (
                        "Authenticated sources require an environment variable NAME "
                        "(never the secret value)."
                    )
                }
            )
        if self.credential_env_var_name and not ENV_VAR_NAME_PATTERN.fullmatch(
            self.credential_env_var_name
        ):
            raise ValidationError(
                {
                    "credential_env_var_name": (
                        "Use an environment variable name such as URLHAUS_AUTH_KEY, "
                        "not a secret value."
                    )
                }
            )

    def __str__(self):
        return self.name


class FeedSyncRunStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    RUNNING = "running", "Running"
    SUCCESS = "success", "Success"
    PARTIAL = "partial", "Partial"
    FAILED = "failed", "Failed"


class FeedSyncRunMode(models.TextChoices):
    """How a sync run obtained its payload (server-assigned, never client-supplied)."""

    FIXTURE = "fixture", "Fixture"
    LIVE = "live", "Live"


SYNC_RUN_COUNTER_FIELDS = (
    "records_fetched",
    "records_created",
    "records_updated",
    "records_skipped",
    "records_failed",
)


class FeedSyncRun(models.Model):
    """One attempted execution of a feed source.

    `POST /api/feeds/sync-runs/` still records `pending` runs only; execution
    happens through `/api/feeds/sources/<slug>/sync/` with an explicit mode.
    """

    FeedSyncRunStatus = FeedSyncRunStatus
    FeedSyncRunMode = FeedSyncRunMode

    feed_source = models.ForeignKey(
        FeedSource,
        on_delete=models.CASCADE,
        related_name="sync_runs",
    )
    status = models.CharField(
        max_length=12,
        choices=FeedSyncRunStatus.choices,
        default=FeedSyncRunStatus.PENDING,
    )
    mode = models.CharField(
        max_length=10,
        choices=FeedSyncRunMode.choices,
        default=FeedSyncRunMode.FIXTURE,
    )
    source_retrieved_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    records_fetched = models.PositiveIntegerField(default=0)
    records_created = models.PositiveIntegerField(default=0)
    records_updated = models.PositiveIntegerField(default=0)
    records_skipped = models.PositiveIntegerField(default=0)
    records_failed = models.PositiveIntegerField(default=0)
    error_summary = models.TextField(blank=True, default="")
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="feed_sync_runs",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "Feed sync run"
        verbose_name_plural = "Feed sync runs"
        indexes = [
            models.Index(fields=["feed_source", "-created_at"]),
            models.Index(fields=["status", "-created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=FeedSyncRunStatus.values),
                name="feed_sync_run_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(mode__in=FeedSyncRunMode.values),
                name="feed_sync_run_valid_mode",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    records_fetched__gte=0,
                    records_created__gte=0,
                    records_updated__gte=0,
                    records_skipped__gte=0,
                    records_failed__gte=0,
                ),
                name="feed_sync_run_counters_non_negative",
            ),
        ]

    def clean(self):
        super().clean()
        self.error_summary = sanitize_error_summary(self.error_summary)
        if self.started_at and self.finished_at and self.finished_at < self.started_at:
            raise ValidationError(
                {"finished_at": "finished_at must be on or after started_at."}
            )
        if self.status == FeedSyncRunStatus.PENDING:
            if self.started_at or self.finished_at or self.source_retrieved_at:
                raise ValidationError(
                    "A pending sync run cannot have started_at, finished_at, or source_retrieved_at."
                )
            if any(getattr(self, field) for field in SYNC_RUN_COUNTER_FIELDS) or self.error_summary:
                raise ValidationError(
                    "A pending sync run cannot have counters or an error summary."
                )
        elif self.status == FeedSyncRunStatus.RUNNING:
            if not self.started_at:
                raise ValidationError(
                    {"started_at": "A running sync run requires started_at."}
                )
            if self.finished_at:
                raise ValidationError(
                    {"finished_at": "A running sync run cannot have finished_at."}
                )
        else:
            if not self.started_at or not self.finished_at:
                raise ValidationError(
                    "Completed sync runs require both started_at and finished_at."
                )

    def __str__(self):
        return f"{self.feed_source_id}:{self.status} ({self.pk or 'new'})"


class ExternalIndicatorType(models.TextChoices):
    """Upstream record type reported by a source (not an Indicator type)."""

    URL = "url", "URL"
    DOMAIN = "domain", "Domain"
    IP = "ip", "IP Address"
    FILE_HASH = "file_hash", "File Hash"
    CVE = "cve", "CVE (vulnerability record)"
    OTHER = "other", "Other"


class ExternalIndicatorRef(models.Model):
    """Provenance link between an external feed record and a local entity.

    `indicator` is intentionally nullable:
    - CISA KEV entries are CVEs, not `domain`/`ip`/`url`/`file_hash` indicators.
      Step 1 does not extend `IndicatorType` with `cve` and does not create fake
      Indicator rows for CVEs.
    - A future separate vulnerability model can own CVE records while this
      table still stores `(feed_source, external_id)` provenance; other future
      non-Indicator entities are likewise supported.
    - `on_delete=SET_NULL` preserves provenance even if a linked Indicator is
      later deleted.

    `raw_metadata` is a bounded, sanitized JSON object; connectors in later
    steps must pass only safe text metadata (never secrets, payloads, or PII).
    """

    ExternalIndicatorType = ExternalIndicatorType

    feed_source = models.ForeignKey(
        FeedSource,
        on_delete=models.CASCADE,
        related_name="external_indicators",
    )
    indicator = models.ForeignKey(
        "intelligence.Indicator",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="external_refs",
    )
    vulnerability = models.ForeignKey(
        "feeds.Vulnerability",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="external_refs",
        help_text="Canonical CVE record for external_type='cve'.",
    )
    external_id = models.CharField(max_length=255)
    external_type = models.CharField(
        max_length=20,
        choices=ExternalIndicatorType.choices,
        default=ExternalIndicatorType.OTHER,
    )
    provenance_url = models.URLField(max_length=500, blank=True, default="")
    source_first_seen = models.DateTimeField(null=True, blank=True)
    source_last_seen = models.DateTimeField(null=True, blank=True)
    imported_at = models.DateTimeField(default=timezone.now)
    raw_metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-imported_at", "-pk"]
        verbose_name = "External indicator reference"
        verbose_name_plural = "External indicator references"
        indexes = [
            models.Index(fields=["indicator"]),
            models.Index(fields=["external_type", "-imported_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["feed_source", "external_id"],
                name="unique_feed_source_external_id",
            ),
            models.CheckConstraint(
                condition=models.Q(external_type__in=ExternalIndicatorType.values),
                name="external_ref_valid_type",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    indicator__isnull=False, vulnerability__isnull=False
                ),
                name="external_ref_single_entity_target",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        self.external_id = (self.external_id or "").strip()
        if not self.external_id:
            errors["external_id"] = "external_id is required."
        if self.indicator_id and self.vulnerability_id:
            errors["__all__"] = (
                "An external reference may link to an Indicator or a Vulnerability, not both."
            )
        if (
            self.source_first_seen
            and self.source_last_seen
            and self.source_first_seen > self.source_last_seen
        ):
            errors["source_last_seen"] = (
                "source_last_seen must be on or after source_first_seen."
            )
        try:
            self.raw_metadata = sanitize_raw_metadata(self.raw_metadata)
        except ValidationError as exc:
            errors.update(exc.message_dict)
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.feed_source_id}:{self.external_id}"


class RansomwareCampaignUse(models.TextChoices):
    """Source-reported ransomware campaign usage; preserves 'unknown' fidelity."""

    YES = "yes", "Known"
    NO = "no", "Not Known"
    UNKNOWN = "unknown", "Unknown"


VULNERABILITY_DISCLAIMER = (
    "CISA KEV lists publicly known exploited vulnerabilities. A listing does not "
    "indicate whether any local system is vulnerable, nor attribute the CVE to any "
    "threat actor; analyst review is required."
)

# Source-derived fields a connector is allowed to update. Classifications,
# provenance ownership, import timestamps and analyst-entered values are never
# overwritten by a feed update.
VULNERABILITY_IMPORTABLE_FIELDS = (
    "vulnerability_name",
    "vendor_project",
    "product",
    "vulnerability_description",
    "date_added",
    "required_action",
    "due_date",
    "known_ransomware_campaign_use",
    "notes",
    "source",
    "source_reference_url",
    "source_last_seen",
    "raw_metadata",
)


class Vulnerability(models.Model):
    """CVE vulnerability record imported from a public source (initially CISA KEV).

    Kept in `apps.feeds` (not `apps.intelligence`) so CVEs never enter the
    `Indicator` table, TF-IDF similarity corpus, risk scoring, graph, or
    timeline builders. Demo records remain `Evidence(data_classification="simulated")`;
    real imported public records use `data_classification="public"`, while
    local test-fixture runs are explicitly marked `simulated` with a fixture
    source label so invented entries are never presented as real CISA records.
    """

    RansomwareCampaignUse = RansomwareCampaignUse

    cve_id = models.CharField(max_length=20)
    vulnerability_name = models.CharField(max_length=300, blank=True)
    vendor_project = models.CharField(max_length=200, blank=True)
    product = models.CharField(max_length=200, blank=True)
    vulnerability_description = models.TextField(blank=True)
    date_added = models.DateField(null=True, blank=True)
    required_action = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    known_ransomware_campaign_use = models.CharField(
        max_length=10,
        choices=RansomwareCampaignUse.choices,
        default=RansomwareCampaignUse.UNKNOWN,
    )
    notes = models.TextField(blank=True)
    source = models.CharField(max_length=120, default="CISA KEV")
    source_reference_url = models.URLField(max_length=500, blank=True, default="")
    source_first_seen = models.DateTimeField(null=True, blank=True)
    source_last_seen = models.DateTimeField(null=True, blank=True)
    imported_at = models.DateTimeField(default=timezone.now)
    raw_metadata = models.JSONField(default=dict, blank=True)
    data_classification = models.CharField(
        max_length=20,
        choices=DataClassification.choices,
        default=DataClassification.PUBLIC,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_added", "cve_id"]
        verbose_name = "Vulnerability"
        verbose_name_plural = "Vulnerabilities"
        indexes = [
            models.Index(fields=["source", "-date_added"]),
            models.Index(fields=["data_classification", "-imported_at"]),
            models.Index(fields=["known_ransomware_campaign_use"]),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower("cve_id"), name="unique_vulnerability_cve_id_ci"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    known_ransomware_campaign_use__in=RansomwareCampaignUse.values
                ),
                name="vulnerability_valid_ransomware_use",
            ),
            models.CheckConstraint(
                condition=models.Q(data_classification__in=DataClassification.values),
                name="vulnerability_valid_classification",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        try:
            self.cve_id = normalize_cve_id(self.cve_id)
        except ValidationError as exc:
            errors.update(exc.message_dict)
        self.source = (self.source or "").strip()
        if not self.source:
            errors["source"] = "source is required."
        if (
            self.source_first_seen
            and self.source_last_seen
            and self.source_first_seen > self.source_last_seen
        ):
            errors["source_last_seen"] = (
                "source_last_seen must be on or after source_first_seen."
            )
        try:
            self.raw_metadata = sanitize_raw_metadata(self.raw_metadata)
        except ValidationError as exc:
            errors.update(exc.message_dict)
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.cve_id
