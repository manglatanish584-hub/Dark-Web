from rest_framework import serializers

from apps.serializers import ModelValidationMixin

from .models import Relationship


class RelationshipSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = Relationship
        fields = [
            "id",
            "relationship_type",
            "description",
            "confidence_level",
            "actor",
            "indicator",
            "activity",
            "evidence",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
