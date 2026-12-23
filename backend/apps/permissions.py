"""Shared API permissions."""

from rest_framework.permissions import BasePermission, SAFE_METHODS


class ReadOnlyOrAdmin(BasePermission):
    """Allow public read-only access; require staff membership for any write.

    Safe methods (GET/HEAD/OPTIONS) return public or simulated intelligence data.
    POST/PUT/PATCH/DELETE are restricted to Django staff/admin users.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)
