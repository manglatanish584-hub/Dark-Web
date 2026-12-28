from django.contrib import admin

from .models import ExternalIndicatorRef, FeedSource, FeedSyncRun, Vulnerability


@admin.register(FeedSource)
class FeedSourceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "slug",
        "enabled",
        "authentication_required",
        "credential_env_var_name",
        "last_synced_at",
    )
    list_filter = ("enabled", "authentication_required")
    search_fields = ("name", "slug", "description", "credential_env_var_name")


@admin.register(FeedSyncRun)
class FeedSyncRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "feed_source",
        "status",
        "mode",
        "source_retrieved_at",
        "triggered_by",
        "records_fetched",
        "created_at",
    )
    list_filter = ("status", "mode", "feed_source")
    search_fields = ("feed_source__name", "error_summary")


@admin.register(ExternalIndicatorRef)
class ExternalIndicatorRefAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "feed_source",
        "external_id",
        "external_type",
        "indicator",
        "vulnerability",
        "imported_at",
    )
    list_filter = ("feed_source", "external_type")
    search_fields = ("external_id", "provenance_url")


@admin.register(Vulnerability)
class VulnerabilityAdmin(admin.ModelAdmin):
    list_display = (
        "cve_id",
        "vendor_project",
        "product",
        "date_added",
        "known_ransomware_campaign_use",
        "source",
        "data_classification",
    )
    list_filter = ("source", "data_classification", "known_ransomware_campaign_use")
    search_fields = ("cve_id", "vulnerability_name", "vendor_project", "product")
