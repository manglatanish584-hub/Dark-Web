from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import RelationshipGraphView, RelationshipViewSet

router = DefaultRouter()
router.register("", RelationshipViewSet, basename="relationship")

# Concrete paths must precede the empty-prefix DefaultRouter, whose
# ^(?P<pk>[^/.]+)/$ pattern would otherwise capture "graph/".
urlpatterns = [
    path("graph/", RelationshipGraphView.as_view(), name="relationship-graph"),
    *router.urls,
]
