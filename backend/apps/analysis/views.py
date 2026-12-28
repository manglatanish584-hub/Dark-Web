"""Defensive similarity analysis and explainable risk assessment APIs."""

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.pagination import StandardResultsSetPagination
from apps.permissions import ReadOnlyOrAdmin
from apps.viewsets import filter_exact_param

from .models import RiskAssessment, RiskCategory, RiskEntityType
from .risk import compute_risk_assessment
from .serializers import (
    RiskAssessmentSerializer,
    RiskCalculateRequestSerializer,
    RiskListQuerySerializer,
    RiskSummarySerializer,
    SimilarityQuerySerializer,
)
from .similarity import (
    ASSOCIATION_DISCLAIMER,
    find_similar,
    suggest_associations,
)

try:
    from apps.notifications.services import notify_risk_assessment
except Exception:  # pragma: no cover
    notify_risk_assessment = None


class SimilarityAnalysisView(APIView):
    """Suggest possible associations via TF-IDF / cosine lexical similarity.

    GET-only: performs no database writes, scraping, or identity inference.
    Public read access follows the project's ReadOnlyOrAdmin convention.
    """

    permission_classes = [ReadOnlyOrAdmin]

    def get(self, request):
        serializer = SimilarityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        if params.get("text"):
            results = find_similar(
                params["text"],
                top_k=params["top_k"],
                min_score=params["min_score"],
            )
            payload = {
                "analysis_type": "tfidf_cosine_similarity",
                "query": {"mode": "text", "text": params["text"]},
                "disclaimer": ASSOCIATION_DISCLAIMER,
                "requires_analyst_review": True,
                "total_suggestions": len(results),
                "results": results,
            }
            return Response(payload, status=status.HTTP_200_OK)

        try:
            payload = suggest_associations(
                params["entity_type"],
                params["id"],
                top_k=params["top_k"],
                min_score=params["min_score"],
            )
        except ObjectDoesNotExist:
            return Response(
                {"detail": "Requested intelligence record does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(payload, status=status.HTTP_200_OK)


class RiskScoreListView(ListAPIView):
    """Paginated, filterable list of explainable risk assessment snapshots.

    By default only the latest assessment per entity is returned; pass
    ``include_history=true`` to include all previous calculation snapshots.
    """

    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    serializer_class = RiskAssessmentSerializer

    def get_queryset(self):
        query = RiskListQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        queryset = RiskAssessment.objects.select_related("calculated_by")
        if not params.get("include_history", False):
            queryset = queryset.filter(is_latest=True)
        queryset = filter_exact_param(queryset, params, "category", "risk_category")
        queryset = filter_exact_param(queryset, params, "entity_type")
        queryset = filter_exact_param(queryset, params, "entity_id")
        if params.get("search"):
            queryset = queryset.filter(entity_label__icontains=params["search"].strip())
        queryset = queryset.order_by(params.get("ordering", "-calculated_at"), "-pk")
        return queryset


class RiskScoreDetailView(RetrieveAPIView):
    """Retrieve one stored risk assessment snapshot with full explanation."""

    permission_classes = [IsAuthenticated]
    serializer_class = RiskAssessmentSerializer
    queryset = RiskAssessment.objects.select_related("calculated_by")

    def get_object(self):
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])


class RiskScoreSummaryView(APIView):
    """Category counts over the latest assessment of each assessed record."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        counts = RiskAssessment.objects.filter(is_latest=True).aggregate(
            total_records=Count("id"),
            low=Count("id", filter=Q(risk_category=RiskCategory.LOW)),
            moderate=Count("id", filter=Q(risk_category=RiskCategory.MODERATE)),
            high=Count("id", filter=Q(risk_category=RiskCategory.HIGH)),
            critical=Count("id", filter=Q(risk_category=RiskCategory.CRITICAL)),
            latest_assessment_at=Max("calculated_at"),
        )
        return Response(RiskSummarySerializer(counts).data, status=status.HTTP_200_OK)


class RiskScoreCalculateView(APIView):
    """Calculate and store an explainable analytical estimate for one record.

    Authenticated analysts may run calculations; source intelligence records
    are read-only here and their confidence levels are never modified.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        payload = RiskCalculateRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        entity_type = payload.validated_data["entity_type"]
        entity_id = payload.validated_data["entity_id"]

        if entity_type == RiskEntityType.ACTOR:
            from apps.actors.models import ThreatActor

            entity = ThreatActor.objects.filter(pk=entity_id).first()
            error = "Selected threat actor does not exist."
            fk_field = "actor"
        else:
            from apps.intelligence.models import Indicator

            entity = Indicator.objects.filter(pk=entity_id).first()
            error = "Selected indicator does not exist."
            fk_field = "indicator"

        if entity is None:
            return Response(
                {"entity_id": [error]}, status=status.HTTP_400_BAD_REQUEST
            )

        result = compute_risk_assessment(entity_type, entity)
        with transaction.atomic():
            RiskAssessment.objects.filter(
                entity_type=entity_type, entity_id=entity.pk
            ).update(is_latest=False)
            assessment = RiskAssessment.objects.create(
                entity_type=entity_type,
                entity_id=entity.pk,
                entity_label=result["entity_label"],
                **{fk_field: entity},
                overall_score=result["overall_score"],
                risk_category=result["risk_category"],
                factors=result["factors"],
                evidence_references=result["evidence_references"],
                missing_data_warnings=result["missing_data_warnings"],
                formula_version=result["formula_version"],
                result_label=result["result_label"],
                disclaimer=result["disclaimer"],
                calculated_by=request.user,
            )
        if notify_risk_assessment:
            notify_risk_assessment(assessment)
        return Response(
            RiskAssessmentSerializer(assessment).data, status=status.HTTP_201_CREATED
        )
