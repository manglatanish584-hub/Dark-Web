from apps.viewsets import BaseIntelligenceViewSet, filter_exact_param

from .models import ThreatActor
from .serializers import ThreatActorSerializer


class ThreatActorViewSet(BaseIntelligenceViewSet):
    """CRUD API for public/fictional threat actor profiles."""

    queryset = ThreatActor.objects.all()
    serializer_class = ThreatActorSerializer
    search_fields = ["name", "aliases", "description"]
    ordering_fields = ["name", "confidence_level", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        return filter_exact_param(
            queryset, self.request.query_params, "confidence_level"
        )
