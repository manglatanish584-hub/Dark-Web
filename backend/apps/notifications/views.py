from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.pagination import StandardResultsSetPagination

from .models import Notification
from .serializers import NotificationListQuerySerializer, NotificationSerializer


class NotificationQueryMixin:
    permission_classes = [IsAuthenticated]

    def get_base_queryset(self):
        # User isolation: only the authenticated recipient's notifications.
        return Notification.objects.filter(recipient=self.request.user).select_related(
            "related_indicator", "related_actor", "related_case"
        )

    def apply_filters(self, queryset):
        query = NotificationListQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        if params.get("severity"):
            queryset = queryset.filter(severity=params["severity"])
        if params.get("alert_type"):
            queryset = queryset.filter(alert_type=params["alert_type"])
        if params.get("is_read") is not None:
            queryset = queryset.filter(is_read=params["is_read"])
        if params.get("search"):
            term = params["search"]
            queryset = queryset.filter(
                Q(title__icontains=term) | Q(message__icontains=term)
            )
        return queryset.order_by("-created_at", "-pk")


class NotificationListView(NotificationQueryMixin, ListAPIView):
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return self.apply_filters(self.get_base_queryset())


class NotificationUnreadListView(NotificationQueryMixin, ListAPIView):
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return self.apply_filters(self.get_base_queryset().filter(is_read=False))


class NotificationUnreadCountView(NotificationQueryMixin, APIView):
    def get(self, request):
        qs = self.get_base_queryset()
        return Response(
            {
                "unread_count": qs.filter(is_read=False).count(),
                "critical_unread_count": qs.filter(is_read=False, severity="critical").count(),
                "high_unread_count": qs.filter(is_read=False, severity="high").count(),
            },
            status=status.HTTP_200_OK,
        )


class NotificationDetailView(NotificationQueryMixin, RetrieveDestroyAPIView):
    serializer_class = NotificationSerializer

    def get_object(self):
        return get_object_or_404(self.get_base_queryset(), pk=self.kwargs["pk"])

    def destroy(self, request, *args, **kwargs):
        notification = self.get_object()
        notification.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationMarkReadView(NotificationQueryMixin, APIView):
    def post(self, request, pk):
        notification = get_object_or_404(self.get_base_queryset(), pk=pk)
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification).data, status=status.HTTP_200_OK)


class NotificationReadAllView(NotificationQueryMixin, APIView):
    def post(self, request):
        updated = self.get_base_queryset().filter(is_read=False).update(is_read=True)
        return Response({"updated": updated}, status=status.HTTP_200_OK)
