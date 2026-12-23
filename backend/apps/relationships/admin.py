from django.contrib import admin

from .models import Relationship


@admin.register(Relationship)
class RelationshipAdmin(admin.ModelAdmin):
    list_display = (
        "relationship_type",
        "actor",
        "indicator",
        "activity",
        "evidence",
        "confidence_level",
        "created_at",
    )
    search_fields = (
        "description",
        "actor__name",
        "indicator__value",
        "activity__title",
        "evidence__title",
    )
    list_filter = ("relationship_type", "confidence_level", "created_at")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)
    list_per_page = 25
    fieldsets = (
        (
            "Association",
            {"fields": ("relationship_type", "description", "confidence_level")},
        ),
        ("Linked entities", {"fields": ("actor", "indicator", "activity")}),
        ("Supporting evidence", {"fields": ("evidence",)}),
        ("Timestamps", {"fields": ("created_at",)}),
    )
