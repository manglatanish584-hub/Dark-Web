from django.contrib import admin

from .models import ThreatActor


@admin.register(ThreatActor)
class ThreatActorAdmin(admin.ModelAdmin):
    list_display = ("name", "confidence_level", "created_at")
    search_fields = ("name", "aliases", "description")
    list_filter = ("confidence_level", "created_at")
    readonly_fields = ("created_at",)
    ordering = ("name",)
    list_per_page = 25
    fieldsets = (
        (None, {"fields": ("name", "aliases", "description", "confidence_level")}),
        ("Timestamps", {"fields": ("created_at",)}),
    )
