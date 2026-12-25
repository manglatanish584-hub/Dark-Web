from django.urls import path

from .views import (
    RiskScoreCalculateView,
    RiskScoreDetailView,
    RiskScoreListView,
    RiskScoreSummaryView,
    SimilarityAnalysisView,
)

urlpatterns = [
    path("similarities/", SimilarityAnalysisView.as_view(), name="similarities"),
    path("risk-scores/", RiskScoreListView.as_view(), name="risk-scores"),
    path("risk-scores/summary/", RiskScoreSummaryView.as_view(), name="risk-score-summary"),
    path("risk-scores/calculate/", RiskScoreCalculateView.as_view(), name="risk-score-calculate"),
    path("risk-scores/<int:pk>/", RiskScoreDetailView.as_view(), name="risk-score-detail"),
]
