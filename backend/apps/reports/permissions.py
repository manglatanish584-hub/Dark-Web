"""Authentication and object-level authorization for saved reports."""

from rest_framework.permissions import BasePermission, SAFE_METHODS


class ReportAccessPermission(BasePermission):
    """Require authentication for reports; staff write, owner/staff read.

    - Anonymous users cannot list, view, export, generate or delete reports.
    - Authenticated non-staff users may only view/export reports they created.
    - Staff users may view/export/delete all reports and generate new ones.
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if request.method not in SAFE_METHODS:
            return bool(user.is_staff)
        return True

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff:
            return True
        return obj.created_by_id == user.pk
