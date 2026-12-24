"""Authorized report generation, listing, detail, JSON export and deletion APIs."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, serializers, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.viewsets import filter_exact_param

from .builder import build_report_data
from .models import REPORT_DISCLAIMER, Report
from .permissions import ReportAccessPermission
from .serializers import (
    ReportGenerateRequestSerializer,
    ReportSerializer,
)


def _authorized_reports(request):
    queryset = Report.objects.select_related("created_by")
    if not request.user.is_staff:
        queryset = queryset.filter(created_by=request.user)
    return queryset


class ReportViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """List, retrieve and delete saved reports with object-level authorization."""

    permission_classes = [ReportAccessPermission]
    serializer_class = ReportSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "updated_at", "title", "report_type"]
    ordering = ["-created_at", "-pk"]

    def get_queryset(self):
        queryset = _authorized_reports(self.request)
        queryset = filter_exact_param(queryset, self.request.query_params, "report_type")
        return filter_exact_param(
            queryset, self.request.query_params, "data_classification"
        )


class ReportGenerateView(APIView):
    """Generate a report from existing database records (staff only)."""

    permission_classes = [ReportAccessPermission]

    def post(self, request):
        input_serializer = ReportGenerateRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        params = input_serializer.validated_data
        should_save = params.get("save", True)

        report_data = build_report_data(params, user=request.user)
        if not should_save:
            return Response(report_data, status=status.HTTP_200_OK)

        report = Report(
            title=report_data["title"],
            report_type=params.get("report_type", "entity_summary"),
            description=params.get("description", ""),
            report_data=report_data,
            disclaimer=REPORT_DISCLAIMER,
            data_classification=report_data["data_classification"],
            created_by=request.user,
        )
        try:
            report.full_clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        report.save()

        return Response(ReportSerializer(report).data, status=status.HTTP_201_CREATED)


class ReportExportView(APIView):
    """Download a saved report as a standalone JSON document."""

    permission_classes = [ReportAccessPermission]

    def get(self, request, pk):
        # Avoid DRF's reserved "format" query param (content negotiation).
        export_format = request.query_params.get("export_format", "json").lower()
        if export_format != "json":
            return Response(
                {"export_format": "Only json export is supported."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        report = get_object_or_404(_authorized_reports(request), pk=pk)
        self.check_object_permissions(request, report)

        payload = {
            "id": report.pk,
            "title": report.title,
            "report_type": report.report_type,
            "description": report.description,
            "data_classification": report.data_classification,
            "created_by": report.created_by.username if report.created_by else None,
            "created_at": report.created_at.isoformat(),
            "updated_at": report.updated_at.isoformat(),
            "disclaimer": report.disclaimer,
            "requires_analyst_review": True,
            "report_data": report.report_data,
        }
        return JsonResponse(
            payload,
            json_dumps_params={"indent": 2, "ensure_ascii": False},
            content_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="report-{report.pk}.json"',
            },
        )
