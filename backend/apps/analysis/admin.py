from django.contrib import admin

from .models import RiskAssessment


@admin.register(RiskAssessment)
class RiskAssessmentAdmin(admin.ModelAdmin):
    list_display = (
        "entity_label",
        "entity_type",
        "overall_score",
        "risk_category",
        "is_latest",
        "calculated_at",
    )
    list_filter = ("entity_type", "risk_category", "is_latest")
    search_fields = ("entity_label",)
    readonly_fields = (
        "entity_type",
        "entity_id",
        "entity_label",
        "actor",
        "indicator",
        "overall_score",
        "risk_category",
        "factors",
        "evidence_references",
        "missing_data_warnings",
        "formula_version",
        "result_label",
        "disclaimer",
        "calculated_by",
        "calculated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
