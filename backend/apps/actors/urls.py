from rest_framework.routers import DefaultRouter

from .views import ThreatActorViewSet

router = DefaultRouter()
router.register("", ThreatActorViewSet, basename="threatactor")

urlpatterns = router.urls
