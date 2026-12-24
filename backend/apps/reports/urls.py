from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ReportExportView, ReportGenerateView, ReportViewSet

router = DefaultRouter()
router.register("", ReportViewSet, basename="report")

# Concrete routes must precede the empty-prefix DefaultRouter so that
# "generate/" is not captured as a report PK.
urlpatterns = [
    path("generate/", ReportGenerateView.as_view(), name="report-generate"),
    path("<int:pk>/export/", ReportExportView.as_view(), name="report-export"),
    *router.urls,
]
