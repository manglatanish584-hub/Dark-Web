from django.urls import path

from .views import (
    CsrfTokenView,
    SessionLoginView,
    SessionLogoutView,
    SessionUserView,
)

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("me/", SessionUserView.as_view(), name="auth-me"),
    path("login/", SessionLoginView.as_view(), name="auth-login"),
    path("logout/", SessionLogoutView.as_view(), name="auth-logout"),
]
