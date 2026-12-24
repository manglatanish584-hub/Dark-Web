"""Validation for report generation requests and persisted report records."""

from rest_framework import serializers

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.serializers import ModelValidationMixin

from .models import Report, ReportType


class ReportSerializer(ModelValidationMixin, serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=None
    )

    class Meta:
        model = Report
        fields = [
            "id",
            "title",
            "report_type",
            "description",
            "disclaimer",
            "data_classification",
            "report_data",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "disclaimer",
            "data_classification",
            "report_data",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]


class ReportGenerateRequestSerializer(serializers.Serializer):
    """Validate all inputs accepted by POST /api/reports/generate/."""

    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    report_type = serializers.ChoiceField(
        choices=ReportType.values, required=False, default=ReportType.ENTITY_SUMMARY
    )
    description = serializers.CharField(
        max_length=2000, required=False, allow_blank=True
    )
    save = serializers.BooleanField(required=False, default=True)

    actor = serializers.IntegerField(min_value=1, required=False)
    indicator = serializers.IntegerField(min_value=1, required=False)
    activity = serializers.IntegerField(min_value=1, required=False)
    evidence = serializers.IntegerField(min_value=1, required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)

    top_k = serializers.IntegerField(min_value=1, max_value=10, required=False, default=5)
    min_score = serializers.FloatField(
        min_value=0.0, max_value=1.0, required=False, default=0.05
    )
    include_similarity = serializers.BooleanField(required=False, default=True)
    include_graph = serializers.BooleanField(required=False, default=True)
    include_timeline = serializers.BooleanField(required=False, default=True)

    def validate(self, attrs):
        start = attrs.get("start_date")
        end = attrs.get("end_date")
        if start and end and start > end:
            raise serializers.ValidationError(
                {"end_date": "end_date must be on or after start_date."}
            )

        existence_checks = (
            ("actor", ThreatActor),
            ("indicator", Indicator),
            ("activity", Activity),
            ("evidence", Evidence),
        )
        for field, model in existence_checks:
            pk = attrs.get(field)
            if pk is not None and not model.objects.filter(pk=pk).exists():
                raise serializers.ValidationError(
                    {field: f"Requested {field} record does not exist."}
                )
        return attrs
