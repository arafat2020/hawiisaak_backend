from django.urls import path
from .user_notification_views import (
    UserNotificationListView,
    UserNotificationMarkReadView,
    UserNotificationMarkAllReadView,
    UserNotificationUnreadCountView,
)

urlpatterns = [
    path('', UserNotificationListView.as_view(), name='user-notification-list'),
    path('<int:pk>/mark-read/', UserNotificationMarkReadView.as_view(), name='user-notification-mark-read'),
    path('mark-all-read/', UserNotificationMarkAllReadView.as_view(), name='user-notification-mark-all-read'),
    path('unread-count/', UserNotificationUnreadCountView.as_view(), name='user-notification-unread-count'),
]
