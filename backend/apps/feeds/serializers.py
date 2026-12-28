"""Read serializers and strict sync-run creation input validation."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.common import DataClassification

from .models import (
    ExternalIndicatorRef,
    FeedSource,
    FeedSyncRun,
    REDACTED,
    VULNERABILITY_DISCLAIMER,
    Vulnerability,
    sanitize_error_summary,
    sanitize_raw_metadata,
)
from .services import SOURCE_FIXTURES


class FeedSourceSerializer(serializers.ModelSerializer):
    """Read-only source definition; `credential_env_var_name` is a NAME only."""

    class Meta:
        model = FeedSource
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "enabled",
            "authentication_required",
            "credential_env_var_name",
            "sync_interval_minutes",
            "last_synced_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FeedSyncRunSerializer(serializers.ModelSerializer):
    feed_source_slug = serializers.CharField(source="feed_source.slug", read_only=True)
    triggered_by_username = serializers.CharField(
        source="triggered_by.username", read_only=True, default=None
    )
    error_summary = serializers.SerializerMethodField()

    class Meta:
        model = FeedSyncRun
        fields = [
            "id",
            "feed_source",
            "feed_source_slug",
            "status",
            "mode",
            "source_retrieved_at",
            "started_at",
            "finished_at",
            "records_fetched",
            "records_created",
            "records_updated",
            "records_skipped",
            "records_failed",
            "error_summary",
            "triggered_by",
            "triggered_by_username",
            "created_at",
        ]
        read_only_fields = fields

    def get_error_summary(self, obj):
        # Defense in depth: sanitize even if a row was inserted via raw ORM.
        return sanitize_error_summary(obj.error_summary)


class ExternalIndicatorRefSerializer(serializers.ModelSerializer):
    """Read-only provenance reference.

    `data_classification` mirrors the linked Vulnerability, or reports
    `simulated` when an Indicator-linked provenance ref carries the local
    fixture marker (`raw_metadata["fixture"]=True`). Public source imports
    report `public`. This keeps fixture data visibly distinct from real public
    imports and simulated demo `Evidence` rows.
    """

    feed_source_name = serializers.CharField(source="feed_source.name", read_only=True)
    feed_source_slug = serializers.CharField(source="feed_source.slug", read_only=True)
    indicator_value = serializers.CharField(
        source="indicator.value", read_only=True, default=None
    )
    vulnerability_cve_id = serializers.CharField(
        source="vulnerability.cve_id", read_only=True, default=None
    )
    data_classification = serializers.SerializerMethodField()
    raw_metadata = serializers.SerializerMethodField()

    class Meta:
        model = ExternalIndicatorRef
        fields = [
            "id",
            "feed_source",
            "feed_source_name",
            "feed_source_slug",
            "indicator",
            "indicator_value",
            "vulnerability",
            "vulnerability_cve_id",
            "external_id",
            "external_type",
            "provenance_url",
            "source_first_seen",
            "source_last_seen",
            "imported_at",
            "raw_metadata",
            "data_classification",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_data_classification(self, obj):
        if obj.vulnerability_id:
            return obj.vulnerability.data_classification
        if (obj.raw_metadata or {}).get("fixture"):
            return DataClassification.SIMULATED
        return DataClassification.PUBLIC

    def get_raw_metadata(self, obj):
        # Defense in depth: sanitize even if a row was inserted via raw ORM.
        try:
            return sanitize_raw_metadata(obj.raw_metadata)
        except DjangoValidationError:
            return {"[redacted]": True, "reason": "invalid_metadata_type", "value": REDACTED}


class VulnerabilitySerializer(serializers.ModelSerializer):
    """Read-only CVE record with sanitized metadata and source provenance.

    A KEV listing is not proof that any local system is vulnerable and does not
    attribute the CVE to a threat actor; the disclaimer is included on every
    response.
    """

    raw_metadata = serializers.SerializerMethodField()
    disclaimer = serializers.SerializerMethodField()
    provenance = serializers.SerializerMethodField()

    class Meta:
        model = Vulnerability
        fields = [
            "id",
            "cve_id",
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
            "source_first_seen",
            "source_last_seen",
            "imported_at",
            "raw_metadata",
            "data_classification",
            "provenance",
            "disclaimer",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_raw_metadata(self, obj):
        try:
            return sanitize_raw_metadata(obj.raw_metadata)
        except DjangoValidationError:
            return {"[redacted]": True, "reason": "invalid_metadata_type", "value": REDACTED}

    def get_disclaimer(self, obj):
        return VULNERABILITY_DISCLAIMER

    def get_provenance(self, obj):
        refs = list(obj.external_refs.select_related("feed_source")[:20])
        return [
            {
                "feed_source_slug": ref.feed_source.slug,
                "feed_source_name": ref.feed_source.name,
                "external_id": ref.external_id,
                "external_type": ref.external_type,
                "provenance_url": ref.provenance_url,
                "source_first_seen": ref.source_first_seen,
                "source_last_seen": ref.source_last_seen,
                "imported_at": ref.imported_at,
            }
            for ref in refs
        ]


class _FeedActionRequestSerializer(serializers.Serializer):
    """Strict input contract for preview/sync actions (no forging status/counters).

    `mode="live"` is the explicit server-side opt-in for contacting the bounded
    official CISA KEV or URLhaus feed. Only whitelisted controls are accepted;
    clients can never supply URLs, headers, API keys, status, counters,
    provenance, or timestamps. Fixture choices are validated against the
    selected feed source by the ingestion service.
    """

    mode = serializers.ChoiceField(choices=("fixture", "live"), required=False, default="fixture")
    fixture = serializers.ChoiceField(
        choices=sorted({name for names in SOURCE_FIXTURES.values() for name in names}),
        required=False,
    )
    max_records = serializers.IntegerField(min_value=1, max_value=5000, required=False)
    allowed_fields = frozenset()

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected = set(data.keys()) - set(self.allowed_fields)
            if unexpected:
                raise serializers.ValidationError(
                    {
                        key: "This field is not allowed in a feed request."
                        for key in sorted(unexpected)
                    }
                )
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs.get("mode") == "live" and "fixture" in attrs:
            raise serializers.ValidationError(
                {"fixture": "Fixture selection is not allowed in live mode."}
            )
        return attrs


class FeedPreviewRequestSerializer(_FeedActionRequestSerializer):
    allowed_fields = frozenset({"mode", "fixture", "max_records"})


class FeedSyncRequestSerializer(_FeedActionRequestSerializer):
    allowed_fields = frozenset({"mode", "fixture", "max_records", "pending_run_id"})
    pending_run_id = serializers.IntegerField(min_value=1, required=False)


class SyncRunCreateSerializer(serializers.Serializer):
    """Validate the ONLY permitted write: requesting a pending sync run.

    Clients may submit `feed_source` (ID) or `source_slug`, and nothing else.
    Status, counters, timestamps, users, and raw metadata cannot be submitted.
    """

    feed_source = serializers.PrimaryKeyRelatedField(
        queryset=FeedSource.objects.all(), required=False
    )
    source_slug = serializers.SlugField(required=False)

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected = set(data.keys()) - {"feed_source", "source_slug"}
            if unexpected:
                raise serializers.ValidationError(
                    {
                        key: "This field is not allowed when requesting a sync run."
                        for key in sorted(unexpected)
                    }
                )
        return super().to_internal_value(data)

    def validate(self, attrs):
        source = attrs.get("feed_source")
        slug = attrs.get("source_slug")
        if source is not None and slug:
            raise serializers.ValidationError(
                "Provide either feed_source or source_slug, not both."
            )
        if source is None and not slug:
            raise serializers.ValidationError(
                "Provide feed_source or source_slug."
            )
        if source is None:
            source = FeedSource.objects.filter(slug=slug).first()
            if source is None:
                raise serializers.ValidationError(
                    {"source_slug": "Unknown feed source slug."}
                )
        if not source.enabled:
            raise serializers.ValidationError(
                "This feed source is disabled; enable it before requesting a sync run."
            )
        attrs["feed_source"] = source
        attrs.pop("source_slug", None)
        return attrs
