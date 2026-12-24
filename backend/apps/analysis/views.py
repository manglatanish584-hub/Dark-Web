"""Read-only defensive similarity analysis API."""

from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.permissions import ReadOnlyOrAdmin

from .serializers import SimilarityQuerySerializer
from .similarity import (
    ASSOCIATION_DISCLAIMER,
    find_similar,
    suggest_associations,
)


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
