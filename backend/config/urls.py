"""
URL configuration for Dark Web Threat Actor Intelligence System.
"""

from django.contrib import admin
from django.urls import include, path

from .views import health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/auth/", include("apps.authentication.urls")),
    path("api/actors/", include("apps.actors.urls")),
    path("api/intelligence/", include("apps.intelligence.urls")),
    path("api/relationships/", include("apps.relationships.urls")),
    path("api/analysis/", include("apps.analysis.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/cases/", include("apps.cases.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/feeds/", include("apps.feeds.urls")),
    path("api/vulnerabilities/", include("apps.feeds.vulnerability_urls")),
]
