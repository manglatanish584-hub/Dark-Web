"""Explicit staff-only permission for every /api/feeds/ endpoint."""

from rest_framework.permissions import BasePermission


class FeedStaffOnly(BasePermission):
    """Require an authenticated Django user with `is_staff=True`.

    The project's DRF default permission is `AllowAny`, so each feed endpoint
    declares this permission explicitly. Anonymous users and authenticated
    non-staff users both receive 403.
    """

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_staff is True)
