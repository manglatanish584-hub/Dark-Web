from rest_framework import serializers

from apps.serializers import ModelValidationMixin

from .models import ThreatActor


class ThreatActorSerializer(ModelValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = ThreatActor
        fields = ["id", "name", "aliases", "description", "confidence_level", "created_at"]
        read_only_fields = ["id", "created_at"]
