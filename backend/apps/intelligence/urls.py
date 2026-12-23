from rest_framework.routers import DefaultRouter

from .views import ActivityViewSet, EvidenceViewSet, IndicatorViewSet

router = DefaultRouter()
router.register("indicators", IndicatorViewSet, basename="indicator")
router.register("evidence", EvidenceViewSet, basename="evidence")
router.register("activities", ActivityViewSet, basename="activity")

urlpatterns = router.urls
