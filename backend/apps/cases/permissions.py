"""Authentication and object-level authorization for investigation cases."""

from django.db.models import Q
from rest_framework.permissions import BasePermission

from .models import InvestigationCase


def authorized_cases(user):
    """Return the cases a user is allowed to see.

    Staff see every case. Analysts only see cases they created or are assigned to.
    """

    queryset = InvestigationCase.objects.select_related("created_by", "assigned_to")
    if not user.is_staff:
        queryset = queryset.filter(Q(created_by=user) | Q(assigned_to=user))
    return queryset


class CaseAccessPermission(BasePermission):
    """Require authentication; restrict writes to case owner/assignee or staff.

    - Anonymous users cannot list, view or modify any case.
    - Staff can view, create, update and delete all cases.
    - Authenticated analysts can view/edit cases they created or are assigned to.
    - Only staff or the case creator may delete a case.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        case = obj if isinstance(obj, InvestigationCase) else obj.case
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff:
            return True
        is_owner = case.created_by_id == user.pk
        is_assignee = case.assigned_to_id == user.pk
        if not (is_owner or is_assignee):
            return False
        if request.method == "DELETE" and not is_owner:
            return False
        return True
