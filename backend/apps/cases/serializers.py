"""Validation and representation for investigation cases and nested resources."""

from rest_framework import serializers

from apps.intelligence.models import Evidence
from apps.serializers import ModelValidationMixin

from .models import (
    CaseActivity,
    CaseEvidence,
    CaseNote,
    CasePriority,
    CaseStatus,
    InvestigationCase,
)


class EvidenceRefSerializer(serializers.ModelSerializer):
    """Read-only view of an existing intelligence Evidence record."""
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
        read_only_fields = fields


class ActorRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    confidence_level = serializers.CharField()


class IndicatorRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    indicator_type = serializers.CharField()
    value = serializers.CharField()


class CaseEvidenceSerializer(serializers.ModelSerializer):
    evidence_detail = EvidenceRefSerializer(source="evidence", read_only=True)
    added_by_username = serializers.CharField(
        source="added_by.username", read_only=True, default=None
    )

    class Meta:
        model = CaseEvidence
        fields = [
            "id",
            "case",
            "evidence",
            "evidence_detail",
            "added_by_username",
            "added_at",
            "notes",
        ]
        read_only_fields = ["id", "case", "evidence_detail", "added_by_username", "added_at"]

    def validate(self, attrs):
        case = self.context.get("case")
        evidence = attrs.get("evidence") or getattr(self.instance, "evidence", None)
        if case and evidence and CaseEvidence.objects.filter(
            case=case, evidence=evidence
        ).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError(
                {"evidence": "This evidence is already linked to the case."}
            )
        return super().validate(attrs)


class CaseNoteSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(
        source="author.username", read_only=True, default=None
    )

    class Meta:
        model = CaseNote
        fields = ["id", "case", "author", "author_username", "note", "created_at"]
        read_only_fields = ["id", "case", "author", "author_username", "created_at"]

    def validate_note(self, value):
        cleaned = (value or "").strip()
        if not cleaned:
            raise serializers.ValidationError("Note text cannot be empty.")
        return cleaned


class CaseActivitySerializer(serializers.ModelSerializer):
    performed_by_username = serializers.CharField(
        source="performed_by.username", read_only=True, default=None
    )

    class Meta:
        model = CaseActivity
        fields = [
            "id",
            "action",
            "description",
            "performed_by_username",
            "timestamp",
        ]
        read_only_fields = fields


class CaseSerializer(ModelValidationMixin, serializers.ModelSerializer):
    assigned_to_username = serializers.CharField(
        source="assigned_to.username", read_only=True, default=None
    )
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=None
    )
    evidence_count = serializers.SerializerMethodField()
    note_count = serializers.SerializerMethodField()
    activity_count = serializers.SerializerMethodField()

    class Meta:
        model = InvestigationCase
        fields = [
            "id",
            "case_id",
            "title",
            "description",
            "priority",
            "status",
            "assigned_to",
            "assigned_to_username",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
            "due_date",
            "evidence_count",
            "note_count",
            "activity_count",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
            "evidence_count",
            "note_count",
            "activity_count",
        ]
        extra_kwargs = {
            "case_id": {"required": False, "allow_blank": True},
            "title": {"max_length": 200},
            "description": {"required": False, "allow_blank": True},
        }

    @staticmethod
    def _annotated_count(obj, annotation, relation):
        value = getattr(obj, annotation, None)
        return value if value is not None else getattr(obj, relation).count()

    def get_evidence_count(self, obj):
        return self._annotated_count(obj, "evidence_count", "case_evidence")

    def get_note_count(self, obj):
        return self._annotated_count(obj, "note_count", "notes")

    def get_activity_count(self, obj):
        return self._annotated_count(obj, "activity_count", "activity_log")

    def validate_case_id(self, value):
        value = (value or "").strip()
        if self.instance and value and value != self.instance.case_id:
            raise serializers.ValidationError("case_id cannot be changed after creation.")
        return value

    def validate_assigned_to(self, value):
        request = self.context.get("request")
        if value and request and not request.user.is_staff and value.pk != request.user.pk:
            raise serializers.ValidationError(
                "Analysts can only assign cases to themselves."
            )
        return value

    def validate_priority(self, value):
        if value not in CasePriority.values:
            raise serializers.ValidationError("Invalid case priority.")
        return value

    def validate_status(self, value):
        if value not in CaseStatus.values:
            raise serializers.ValidationError("Invalid case status.")
        return value


class CaseDetailSerializer(CaseSerializer):
    """Full case view with linked intelligence derived from existing records."""

    linked_actors = serializers.SerializerMethodField()
    linked_indicators = serializers.SerializerMethodField()
    linked_evidence = CaseEvidenceSerializer(source="case_evidence", many=True, read_only=True)
    notes = CaseNoteSerializer(many=True, read_only=True)
    activity = CaseActivitySerializer(source="activity_log", many=True, read_only=True)

    class Meta(CaseSerializer.Meta):
        fields = CaseSerializer.Meta.fields + [
            "linked_actors",
            "linked_indicators",
            "linked_evidence",
            "notes",
            "activity",
        ]
        read_only_fields = CaseSerializer.Meta.read_only_fields + [
            "linked_actors",
            "linked_indicators",
            "linked_evidence",
            "notes",
            "activity",
        ]

    @staticmethod
    def _evidence_queryset(obj):
        evidence_ids = obj.case_evidence.values_list("evidence_id", flat=True)
        return Evidence.objects.filter(pk__in=evidence_ids)

    def get_linked_actors(self, obj):
        actors = {}
        for evidence in self._evidence_queryset(obj):
            for actor in evidence.activities.values_list(
                "actors__id", "actors__name", "actors__confidence_level"
            ):
                if actor[0] is not None:
                    actors[actor[0]] = {
                        "id": actor[0],
                        "name": actor[1],
                        "confidence_level": actor[2],
                    }
            for actor in evidence.relationships.values_list(
                "actor__id", "actor__name", "actor__confidence_level"
            ):
                if actor[0] is not None:
                    actors[actor[0]] = {
                        "id": actor[0],
                        "name": actor[1],
                        "confidence_level": actor[2],
                    }
        return sorted(actors.values(), key=lambda item: item["name"])

    def get_linked_indicators(self, obj):
        indicators = {}
        for evidence in self._evidence_queryset(obj):
            for indicator in evidence.activities.values_list(
                "indicators__id", "indicators__indicator_type", "indicators__value"
            ):
                if indicator[0] is not None:
                    indicators[indicator[0]] = {
                        "id": indicator[0],
                        "indicator_type": indicator[1],
                        "value": indicator[2],
                    }
            for indicator in evidence.relationships.values_list(
                "indicator__id", "indicator__indicator_type", "indicator__value"
            ):
                if indicator[0] is not None:
                    indicators[indicator[0]] = {
                        "id": indicator[0],
                        "indicator_type": indicator[1],
                        "value": indicator[2],
                    }
        return sorted(indicators.values(), key=lambda item: (item["indicator_type"], item["value"]))
