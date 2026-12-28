from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Notification, NotificationSeverity, NotificationType


class NotificationSerializer(serializers.ModelSerializer):
    recipient_username = serializers.CharField(source="recipient.username", read_only=True)
    related_indicator_value = serializers.CharField(
        source="related_indicator.value", read_only=True, default=None
    )
    related_actor_name = serializers.CharField(
        source="related_actor.name", read_only=True, default=None
    )
    related_case_case_id = serializers.CharField(
        source="related_case.case_id", read_only=True, default=None
    )
    related_case_title = serializers.CharField(
        source="related_case.title", read_only=True, default=None
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "recipient_username",
            "title",
            "message",
            "alert_type",
            "severity",
            "related_indicator",
            "related_indicator_value",
            "related_actor",
            "related_actor_name",
            "related_case",
            "related_case_case_id",
            "related_case_title",
            "is_read",
            "created_at",
        ]
        read_only_fields = fields


class NotificationListQuerySerializer(serializers.Serializer):
    severity = serializers.ChoiceField(
        choices=NotificationSeverity.choices, required=False
    )
    alert_type = serializers.ChoiceField(choices=NotificationType.choices, required=False)
    # allow_null+default=None prevents QueryDict/HTML form parsing from coercing
    # a missing value to False (which would silently hide read notifications).
    is_read = serializers.BooleanField(required=False, allow_null=True, default=None)
    search = serializers.CharField(required=False, allow_blank=True, max_length=120)

    def validate_search(self, value):
        return (value or "").strip()


class MarkReadSerializer(serializers.Serializer):
    # empty body accepted; keeps endpoint explicit
    pass
