from apps.viewsets import BaseIntelligenceViewSet, filter_exact_param, filter_int_param

from .models import Relationship
from .serializers import RelationshipSerializer


class RelationshipViewSet(BaseIntelligenceViewSet):
    """CRUD API for non-identity associations between intelligence entities."""

    queryset = Relationship.objects.all()
    serializer_class = RelationshipSerializer
    search_fields = [
        "description",
        "actor__name",
        "indicator__value",
        "activity__title",
        "evidence__title",
    ]
    ordering_fields = ["relationship_type", "confidence_level", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        queryset = filter_exact_param(queryset, params, "relationship_type")
        queryset = filter_exact_param(queryset, params, "confidence_level")
        queryset = filter_int_param(queryset, params, "actor", "actor_id")
        queryset = filter_int_param(queryset, params, "indicator", "indicator_id")
        queryset = filter_int_param(queryset, params, "activity", "activity_id")
        queryset = filter_int_param(queryset, params, "evidence", "evidence_id")
        return queryset
