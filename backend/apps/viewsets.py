"""Shared DRF viewset base and small query-parameter helpers."""

from rest_framework import filters, viewsets

from .permissions import ReadOnlyOrAdmin


class BaseIntelligenceViewSet(viewsets.ModelViewSet):
    """Full CRUD for staff; read-only search/ordering for everyone else."""

    permission_classes = [ReadOnlyOrAdmin]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]


def filter_exact_param(queryset, params, name, field_name=None):
    """Apply a simple exact-match query parameter if provided."""
    value = params.get(name)
    if value not in (None, ""):
        queryset = queryset.filter(**{field_name or name: value})
    return queryset


def filter_int_param(queryset, params, name, field_name=None):
    """Apply an integer ID query parameter; invalid input returns no rows."""
    value = params.get(name)
    if value in (None, ""):
        return queryset
    try:
        return queryset.filter(**{field_name or name: int(value)})
    except (TypeError, ValueError):
        return queryset.none()
