from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ExternalIndicatorRefViewSet,
    FeedSourcePreviewView,
    FeedSourceSyncView,
    FeedSourceViewSet,
    FeedSyncRunViewSet,
    VulnerabilityViewSet,
)

router = DefaultRouter()
router.register("sources", FeedSourceViewSet, basename="feed-source")
router.register("sync-runs", FeedSyncRunViewSet, basename="feed-sync-run")
router.register(
    "external-indicators", ExternalIndicatorRefViewSet, basename="external-indicator-ref"
)

urlpatterns = [
    path("sources/<slug:slug>/preview/", FeedSourcePreviewView.as_view(), name="feed-source-preview"),
    path("sources/<slug:slug>/sync/", FeedSourceSyncView.as_view(), name="feed-source-sync"),
    *router.urls,
]
