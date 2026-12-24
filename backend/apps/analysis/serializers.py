"""Input validation for read-only similarity analysis queries."""

from rest_framework import serializers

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
