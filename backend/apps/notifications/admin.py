from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "recipient", "alert_type", "severity", "is_read", "created_at")
    list_filter = ("alert_type", "severity", "is_read")
    search_fields = ("title", "message", "recipient__username")
