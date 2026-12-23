from django.contrib import admin

from .models import Activity, Evidence, Indicator


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = (
        "value",
        "indicator_type",
        "confidence_level",
        "first_seen",
        "last_seen",
        "created_at",
    )
    search_fields = ("value", "description")
    list_filter = (
        "indicator_type",
        "confidence_level",
        "first_seen",
        "last_seen",
        "created_at",
    )
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)
    list_per_page = 25
    fieldsets = (
        (None, {"fields": ("indicator_type", "value", "description", "confidence_level")}),
        ("Sighting dates", {"fields": ("first_seen", "last_seen")}),
        ("Timestamps", {"fields": ("created_at",)}),
    )


@admin.register(Evidence)
class EvidenceAdmin(admin.ModelAdmin):
    list_display = ("title", "source_name", "data_classification", "collected_at")
    search_fields = ("title", "source_name", "source_url", "description")
    list_filter = ("data_classification", "collected_at")
    # collected_at is editable so an analyst can record the real collection
    # time of a public/simulated source; created timestamps are read-only.
    ordering = ("-collected_at",)
    list_per_page = 25
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "source_name",
                    "source_url",
                    "description",
                    "data_classification",
                    "collected_at",
                )
            },
        ),
    )


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("title", "activity_type", "event_date", "created_at")
    search_fields = ("title", "description")
    list_filter = ("activity_type", "event_date", "actors", "indicators")
    readonly_fields = ("created_at",)
    # Easy two-pane selection for ManyToMany relationships.
    filter_horizontal = ("actors", "indicators", "evidence")
    ordering = ("-event_date",)
    list_per_page = 25
    fieldsets = (
        (None, {"fields": ("title", "description", "activity_type", "event_date")}),
        ("Linked entities", {"fields": ("actors", "indicators", "evidence")}),
        ("Timestamps", {"fields": ("created_at",)}),
    )
