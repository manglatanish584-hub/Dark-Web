"""Staff-only feed management and vulnerability read APIs.

Step 1 remains pending-only on `/api/feeds/sync-runs/`. Fixture preview/sync
actions stay local-only by default; explicitly selecting `mode="live"` enables
a bounded read-only fetch of the official CISA KEV JSON catalog or URLhaus
recent-URLs API for staff users.
"""

from django.conf import settings
from rest_framework import filters, mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.pagination import StandardResultsSetPagination
from apps.viewsets import filter_exact_param, filter_int_param

from .models import (
    ExternalIndicatorRef,
    FeedSource,
    FeedSyncRun,
    FeedSyncRunStatus,
    VULNERABILITY_DISCLAIMER,
    Vulnerability,
)
from .permissions import FeedStaffOnly
from .serializers import (
    ExternalIndicatorRefSerializer,
    FeedPreviewRequestSerializer,
    FeedSourceSerializer,
    FeedSyncRequestSerializer,
    FeedSyncRunSerializer,
    SyncRunCreateSerializer,
    VulnerabilitySerializer,
)
from .connectors.cisa_kev import OFFICIAL_CISA_KEV_JSON_URL
from .connectors.urlhaus import URLHAUS_DISCLAIMER
from .services import (
    SOURCE_FIXTURES,
    SUPPORTED_LIVE_SOURCE_SLUGS,
    ServiceValidationError,
    default_fixture_for,
    execute_fixture_sync,
    execute_live_sync,
    preview_feed_sync,
    preview_live_sync,
    urlhaus_live_url,
)

PENDING_RUN_MESSAGE = (
    "Sync execution is not implemented on /api/feeds/sync-runs/. "
    "A pending sync run was recorded; no external feed was contacted. "
    "Use POST /api/feeds/sources/<slug>/sync/ for fixture-based or explicit live execution."
)


class FeedBaseReadOnlyViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [FeedStaffOnly]
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]


class FeedSourceViewSet(FeedBaseReadOnlyViewSet):
    """GET /api/feeds/sources/ — list source definitions."""

    permission_classes = [FeedStaffOnly]
    serializer_class = FeedSourceSerializer
    search_fields = ["name", "slug", "description", "credential_env_var_name"]
    ordering_fields = ["name", "created_at", "updated_at", "last_synced_at"]
    ordering = ["name"]

    def get_queryset(self):
        queryset = FeedSource.objects.all()
        enabled = self.request.query_params.get("enabled")
        if enabled is not None and enabled != "":
            if enabled.lower() in ("true", "1"):
                queryset = queryset.filter(enabled=True)
            elif enabled.lower() in ("false", "0"):
                queryset = queryset.filter(enabled=False)
            else:
                return queryset.none()
        return queryset


class FeedSyncRunViewSet(
    mixins.ListModelMixin, viewsets.GenericViewSet
):
    """GET /api/feeds/sync-runs/ and POST /api/feeds/sync-runs/ (pending only)."""

    permission_classes = [FeedStaffOnly]
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["error_summary", "feed_source__name", "feed_source__slug"]
    ordering_fields = ["created_at", "started_at", "finished_at", "status"]
    ordering = ["-created_at", "-pk"]

    def get_serializer_class(self):
        if self.action == "create":
            return SyncRunCreateSerializer
        return FeedSyncRunSerializer

    def get_queryset(self):
        queryset = FeedSyncRun.objects.select_related("feed_source", "triggered_by")
        params = self.request.query_params
        queryset = filter_int_param(queryset, params, "feed_source")
        queryset = filter_exact_param(queryset, params, "status")
        queryset = filter_exact_param(queryset, params, "source_slug", "feed_source__slug")
        queryset = filter_int_param(queryset, params, "triggered_by")
        return queryset

    def create(self, request, *args, **kwargs):
        """Record a pending run for an enabled source; do NOT execute a sync."""
        input_serializer = self.get_serializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        run = FeedSyncRun.objects.create(
            feed_source=input_serializer.validated_data["feed_source"],
            status=FeedSyncRunStatus.PENDING,
            triggered_by=request.user,
        )
        return Response(
            {
                "run": FeedSyncRunSerializer(run).data,
                "execution_implemented": False,
                "message": PENDING_RUN_MESSAGE,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class ExternalIndicatorRefViewSet(FeedBaseReadOnlyViewSet):
    """GET /api/feeds/external-indicators/ — list provenance references."""

    permission_classes = [FeedStaffOnly]
    serializer_class = ExternalIndicatorRefSerializer
    search_fields = ["external_id", "provenance_url", "feed_source__name"]
    ordering_fields = ["imported_at", "created_at", "external_id", "external_type"]
    ordering = ["-imported_at", "-pk"]

    def get_queryset(self):
        queryset = ExternalIndicatorRef.objects.select_related(
            "feed_source", "indicator", "vulnerability"
        )
        params = self.request.query_params
        queryset = filter_int_param(queryset, params, "feed_source")
        queryset = filter_exact_param(queryset, params, "source_slug", "feed_source__slug")
        queryset = filter_exact_param(queryset, params, "external_type")
        queryset = filter_exact_param(queryset, params, "external_id")
        queryset = filter_int_param(queryset, params, "indicator")
        queryset = filter_int_param(queryset, params, "vulnerability")
        return queryset


class VulnerabilityViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """GET /api/vulnerabilities/ and /api/vulnerabilities/<id>/ (staff only)."""

    permission_classes = [FeedStaffOnly]
    serializer_class = VulnerabilitySerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = [
        "cve_id",
        "vulnerability_name",
        "vendor_project",
        "product",
        "vulnerability_description",
    ]
    ordering_fields = [
        "cve_id",
        "date_added",
        "due_date",
        "imported_at",
        "created_at",
        "updated_at",
    ]
    ordering = ["-date_added", "cve_id"]

    def get_queryset(self):
        queryset = Vulnerability.objects.all()
        params = self.request.query_params
        queryset = filter_exact_param(queryset, params, "cve_id")
        queryset = filter_exact_param(queryset, params, "source")
        queryset = filter_exact_param(queryset, params, "data_classification")
        queryset = filter_exact_param(
            queryset, params, "known_ransomware_campaign_use"
        )
        date_from = params.get("date_added_from")
        if date_from:
            queryset = queryset.filter(date_added__gte=date_from)
        date_to = params.get("date_added_to")
        if date_to:
            queryset = queryset.filter(date_added__lte=date_to)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["disclaimer"] = VULNERABILITY_DISCLAIMER
        return response


def _live_mode_guard(feed_source, mode):
    """Return a 400 Response when explicit live mode is not permitted, else None."""
    if mode != "live":
        return None
    if feed_source.slug not in SUPPORTED_LIVE_SOURCE_SLUGS:
        return Response(
            {
                "detail": (
                    "Live fetching is implemented only for the 'cisa-kev' and "
                    "'urlhaus' sources."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not getattr(settings, "FEED_LIVE_ENABLED", True):
        return Response(
            {"detail": "Live feed fetching is disabled by server configuration."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return None


def _fixture_guard(feed_source, fixture_name):
    """Reject fixtures that do not belong to the selected feed source."""
    if fixture_name not in SOURCE_FIXTURES.get(feed_source.slug, {}):
        return Response(
            {"fixture": "Fixture does not belong to this feed source."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return None


class FeedSourcePreviewView(APIView):
    """POST /api/feeds/sources/<slug>/preview/ — validate & preview without writes."""

    permission_classes = [FeedStaffOnly]

    def post(self, request, slug):
        input_serializer = FeedPreviewRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        feed_source = FeedSource.objects.filter(slug=slug).first()
        if feed_source is None:
            return Response(
                {"detail": "Unknown feed source slug."}, status=status.HTTP_404_NOT_FOUND
            )
        mode = input_serializer.validated_data.get("mode", "fixture")
        guard = _live_mode_guard(feed_source, mode)
        if guard is not None:
            return guard
        fixture_name = input_serializer.validated_data.get("fixture") or default_fixture_for(
            feed_source
        )
        guard = _fixture_guard(feed_source, fixture_name)
        if guard is not None:
            return guard
        if mode == "live":
            preview = preview_live_sync(
                feed_source,
                max_records=input_serializer.validated_data.get("max_records"),
            )
        else:
            preview = preview_feed_sync(
                feed_source,
                fixture_name=fixture_name,
                max_records=input_serializer.validated_data.get("max_records"),
            )
        if not preview["valid"]:
            return Response(preview, status=status.HTTP_400_BAD_REQUEST)
        return Response(preview, status=status.HTTP_200_OK)


class FeedSourceSyncView(APIView):
    """POST /api/feeds/sources/<slug>/sync/ — fixture or explicit live ingestion."""

    permission_classes = [FeedStaffOnly]

    def post(self, request, slug):
        input_serializer = FeedSyncRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        feed_source = FeedSource.objects.filter(slug=slug).first()
        if feed_source is None:
            return Response(
                {"detail": "Unknown feed source slug."}, status=status.HTTP_404_NOT_FOUND
            )
        if not feed_source.enabled:
            return Response(
                {"detail": "This feed source is disabled; enable it before executing a sync."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        mode = input_serializer.validated_data.get("mode", "fixture")
        guard = _live_mode_guard(feed_source, mode)
        if guard is not None:
            return guard
        fixture_name = input_serializer.validated_data.get("fixture") or default_fixture_for(
            feed_source
        )
        guard = _fixture_guard(feed_source, fixture_name)
        if guard is not None:
            return guard
        pending_run = None
        pending_run_id = input_serializer.validated_data.get("pending_run_id")
        if pending_run_id is not None:
            pending_run = FeedSyncRun.objects.filter(
                pk=pending_run_id, feed_source=feed_source
            ).first()
            if pending_run is None:
                return Response(
                    {"pending_run_id": "Unknown pending run for this feed source."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        try:
            if mode == "live":
                run = execute_live_sync(
                    feed_source,
                    triggered_by=request.user,
                    run=pending_run,
                    max_records=input_serializer.validated_data.get("max_records"),
                )
            else:
                run = execute_fixture_sync(
                    feed_source,
                    triggered_by=request.user,
                    fixture_name=fixture_name,
                    run=pending_run,
                    max_records=input_serializer.validated_data.get("max_records"),
                )
        except ServiceValidationError as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST
            )
        live_source_url = ""
        if mode == "live":
            live_source_url = (
                OFFICIAL_CISA_KEV_JSON_URL
                if feed_source.slug == "cisa-kev"
                else urlhaus_live_url(input_serializer.validated_data.get("max_records"))
            )
        if mode == "live" and feed_source.slug == "cisa-kev":
            message = "Live CISA KEV synchronization executed from the official public JSON catalog."
        elif mode == "live":
            message = (
                "Live URLhaus synchronization executed from the bounded official "
                "recent-URLs API (metadata only)."
            )
        else:
            message = "Fixture-based ingestion executed. No external feed was contacted."
        return Response(
            {
                "run": FeedSyncRunSerializer(run).data,
                "mode": run.mode,
                "message": message,
                "disclaimer": (
                    VULNERABILITY_DISCLAIMER
                    if feed_source.slug == "cisa-kev"
                    else URLHAUS_DISCLAIMER
                ),
                "no_external_api_called": mode != "live",
                "source_url": live_source_url,
            },
            status=status.HTTP_200_OK,
        )
