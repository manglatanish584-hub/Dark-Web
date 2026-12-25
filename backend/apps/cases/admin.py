from django.contrib import admin

from .models import CaseActivity, CaseEvidence, CaseNote, InvestigationCase


@admin.register(InvestigationCase)
class InvestigationCaseAdmin(admin.ModelAdmin):
    list_display = (
        "case_id",
        "title",
        "priority",
        "status",
        "assigned_to",
        "created_by",
        "due_date",
        "updated_at",
    )
    list_filter = ("priority", "status", "created_at", "updated_at")
    search_fields = ("case_id", "title", "description")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CaseEvidence)
class CaseEvidenceAdmin(admin.ModelAdmin):
    list_display = ("case", "evidence", "added_by", "added_at")
    list_filter = ("added_at",)
    search_fields = ("case__case_id", "evidence__title")


@admin.register(CaseNote)
class CaseNoteAdmin(admin.ModelAdmin):
    list_display = ("case", "author", "created_at")
    search_fields = ("case__case_id", "note")


@admin.register(CaseActivity)
class CaseActivityAdmin(admin.ModelAdmin):
    list_display = ("case", "action", "performed_by", "timestamp")
    list_filter = ("action", "timestamp")
    search_fields = ("case__case_id", "description")
