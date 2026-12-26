"""Input validation and output serialization for analysis APIs."""

from rest_framework import serializers

from .models import RiskAssessment, RiskCategory, RiskEntityType
from .risk import RISK_DISCLAIMER
from .similarity import (
    DEFAULT_MIN_SCORE,
    DEFAULT_TOP_K,
    ENTITY_TYPES,
    MAX_TEXT_LENGTH,
    MAX_TOP_K,
)


class SimilarityQuerySerializer(serializers.Serializer):
    """Validate query parameters for /api/analysis/similarities/."""

    entity_type = serializers.ChoiceField(choices=ENTITY_TYPES, required=False)
    id = serializers.IntegerField(min_value=1, required=False)
    text = serializers.CharField(
        max_length=MAX_TEXT_LENGTH, allow_blank=True, required=False
    )
    top_k = serializers.IntegerField(
        min_value=1, max_value=MAX_TOP_K, required=False, default=DEFAULT_TOP_K
    )
    min_score = serializers.FloatField(
        min_value=0.0, max_value=1.0, required=False, default=DEFAULT_MIN_SCORE
    )

    def validate(self, attrs):
        has_entity = bool(attrs.get("entity_type") or attrs.get("id"))
        has_text = bool(attrs.get("text", "").strip())

        if has_entity and has_text:
            raise serializers.ValidationError(
                "Provide either entity_type + id, or text, not both."
            )
        if has_entity:
            if not attrs.get("entity_type") or not attrs.get("id"):
                raise serializers.ValidationError(
                    "Both entity_type and id are required for a record query."
                )
        elif not has_text:
            raise serializers.ValidationError(
                "Provide entity_type + id, or non-empty text."
            )
        return attrs


class RiskAssessmentSerializer(serializers.ModelSerializer):
    """Explainable risk assessment snapshot for API responses."""

    calculated_by_username = serializers.CharField(
        source="calculated_by.username", read_only=True, default=None
    )
    result_label = serializers.CharField(read_only=True)
    classification = serializers.SerializerMethodField()
    requires_analyst_review = serializers.SerializerMethodField()

    class Meta:
        model = RiskAssessment
        fields = [
            "id",
            "entity_type",
            "entity_id",
            "entity_label",
            "overall_score",
            "risk_category",
            "factors",
            "evidence_references",
            "missing_data_warnings",
            "formula_version",
            "result_label",
            "classification",
            "requires_analyst_review",
            "disclaimer",
            "is_latest",
            "calculated_by_username",
            "calculated_at",
        ]
        read_only_fields = fields

    def get_classification(self, obj):
        return "analytical_estimate"

    def get_requires_analyst_review(self, obj):
        return True


class RiskCalculateRequestSerializer(serializers.Serializer):
    """Validate POST /api/analysis/risk-scores/calculate/ payload."""

    entity_type = serializers.ChoiceField(choices=RiskEntityType.choices)
    entity_id = serializers.IntegerField(min_value=1)


class RiskListQuerySerializer(serializers.Serializer):
    """Validate list query parameters for risk assessments."""

    category = serializers.ChoiceField(choices=RiskCategory.choices, required=False)
    entity_type = serializers.ChoiceField(choices=RiskEntityType.choices, required=False)
    entity_id = serializers.IntegerField(min_value=1, required=False)
    include_history = serializers.BooleanField(required=False, default=False)
    search = serializers.CharField(max_length=200, allow_blank=True, required=False)
    ordering = serializers.ChoiceField(
        choices=[
            "-calculated_at",
            "calculated_at",
            "-overall_score",
            "overall_score",
            "entity_label",
            "-entity_label",
        ],
        required=False,
    )


class RiskSummarySerializer(serializers.Serializer):
    """Dashboard risk category counts over latest assessments."""

    total_records = serializers.IntegerField()
    low = serializers.IntegerField()
    moderate = serializers.IntegerField()
    high = serializers.IntegerField()
    critical = serializers.IntegerField()
    latest_assessment_at = serializers.DateTimeField(allow_null=True)
    disclaimer = serializers.CharField(default=RISK_DISCLAIMER)

