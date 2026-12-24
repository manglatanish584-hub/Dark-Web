from django.urls import path

from .views import SimilarityAnalysisView

urlpatterns = [
    path("similarities/", SimilarityAnalysisView.as_view(), name="similarities"),
]
