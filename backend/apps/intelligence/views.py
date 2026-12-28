from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions import ReadOnlyOrAdmin
from apps.viewsets import (
    BaseIntelligenceViewSet,
    filter_exact_param,
    filter_int_param,
)

from .models import Activity, Evidence, Indicator
from .serializers import ActivitySerializer, EvidenceSerializer, IndicatorSerializer
from .timeline import TimelineQuerySerializer, build_timeline

try:
    from apps.notifications.services import notify_evidence_created, notify_indicator_created
except Exception:  # pragma: no cover - notifications app may be unavailable during migrations
    notify_evidence_created = notify_indicator_created = None


class ActivityTimelineView(APIView):
    """Read-only chronological timeline (no pagination envelope)."""

    permission_classes = [ReadOnlyOrAdmin]

    def get(self, request):
        serializer = TimelineQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        payload = build_timeline(serializer.validated_data)
        return Response(payload, status=status.HTTP_200_OK)


class IndicatorViewSet(BaseIntelligenceViewSet):
    """CRUD API for technical indicators from public/simulated sources."""

    queryset = Indicator.objects.all()
    serializer_class = IndicatorSerializer
    search_fields = ["value", "description"]
    ordering_fields = ["value", "indicator_type", "first_seen", "last_seen", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        queryset = filter_exact_param(queryset, params, "indicator_type")
        queryset = filter_exact_param(queryset, params, "confidence_level")
        return queryset

    def perform_create(self, serializer):
        indicator = serializer.save()
        if notify_indicator_created:
            notify_indicator_created(indicator)


class EvidenceViewSet(BaseIntelligenceViewSet):
    """CRUD API for public or simulated evidence references."""

    queryset = Evidence.objects.all()
    serializer_class = EvidenceSerializer
    search_fields = ["title", "source_name", "source_url", "description"]
    ordering_fields = ["title", "data_classification", "collected_at"]
    ordering = ["-collected_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        return filter_exact_param(
            queryset, self.request.query_params, "data_classification"
        )

    def perform_create(self, serializer):
        evidence = serializer.save()
        if notify_evidence_created:
            notify_evidence_created(evidence)


class ActivityViewSet(BaseIntelligenceViewSet):
    """CRUD API for threat activity timeline records."""

    queryset = Activity.objects.all()
    serializer_class = ActivitySerializer
    search_fields = ["title", "description"]
    ordering_fields = ["title", "activity_type", "event_date", "created_at"]
    ordering = ["-event_date"]

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        queryset = filter_exact_param(queryset, params, "activity_type")
        queryset = filter_int_param(queryset, params, "actor", "actors__id")
        queryset = filter_int_param(queryset, params, "indicator", "indicators__id")
        return queryset.distinct()
