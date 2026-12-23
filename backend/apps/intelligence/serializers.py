from rest_framework import serializers

from apps.serializers import ModelValidationMixin

from .models import Activity, Evidence, Indicator


class IndicatorSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Indicator
        fields = [
            "id",
            "indicator_type",
            "value",
            "description",
            "confidence_level",
            "first_seen",
            "last_seen",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class EvidenceSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Evidence
        fields = [
            "id",
            "title",
            "source_name",
            "source_url",
            "description",
            "collected_at",
            "data_classification",
        ]
        read_only_fields = ["id"]


class ActivitySerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Activity
        fields = [
            "id",
            "title",
            "description",
            "activity_type",
            "event_date",
            "actors",
            "indicators",
            "evidence",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
