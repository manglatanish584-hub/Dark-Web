from django.urls import path

from .views import (
    NotificationDetailView,
    NotificationListView,
    NotificationMarkReadView,
    NotificationReadAllView,
    NotificationUnreadCountView,
    NotificationUnreadListView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path("unread/", NotificationUnreadListView.as_view(), name="notification-unread"),
    path("unread-count/", NotificationUnreadCountView.as_view(), name="notification-unread-count"),
    path("read-all/", NotificationReadAllView.as_view(), name="notification-read-all"),
    path("<int:pk>/", NotificationDetailView.as_view(), name="notification-detail"),
    path("<int:pk>/read/", NotificationMarkReadView.as_view(), name="notification-read"),
]
