from django.contrib import admin

from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "report_type",
        "data_classification",
        "created_by",
        "created_at",
        "updated_at",
    )
    list_filter = ("report_type", "data_classification", "created_at")
    search_fields = ("title", "description")
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "created_at"
