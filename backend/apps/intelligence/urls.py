from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ActivityTimelineView,
    ActivityViewSet,
    EvidenceViewSet,
    IndicatorViewSet,
)

router = DefaultRouter()
router.register("indicators", IndicatorViewSet, basename="indicator")
router.register("evidence", EvidenceViewSet, basename="evidence")
router.register("activities", ActivityViewSet, basename="activity")

urlpatterns = [
    path("timeline/", ActivityTimelineView.as_view(), name="activity-timeline"),
    *router.urls,
]
