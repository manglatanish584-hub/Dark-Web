from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    CaseActivityListView,
    CaseAssigneesView,
    CaseEvidenceListView,
    CaseEvidenceRemoveView,
    CaseNotesView,
    CaseSummaryView,
    CaseViewSet,
)

router = DefaultRouter()
router.register("", CaseViewSet, basename="case")

# Concrete routes precede the empty-prefix router so their paths are not
# captured as a numeric case PK.
urlpatterns = [
    path("summary/", CaseSummaryView.as_view(), name="case-summary"),
    path("assignees/", CaseAssigneesView.as_view(), name="case-assignees"),
    path("<int:pk>/notes/", CaseNotesView.as_view(), name="case-notes"),
    path("<int:pk>/evidence/", CaseEvidenceListView.as_view(), name="case-evidence"),
    path(
        "<int:pk>/evidence/<int:evidence_id>/",
        CaseEvidenceRemoveView.as_view(),
        name="case-evidence-remove",
    ),
    path("<int:pk>/activity/", CaseActivityListView.as_view(), name="case-activity"),
    *router.urls,
]
