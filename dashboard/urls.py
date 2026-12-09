from django.urls import path
from .views import (
    AdminDashboardView,
    AdminUserListView,
    AdminEquipmentListView,
    AdminWorkoutListView,
    AdminScanVolumeView, AdminScanLogListView,
    SupportTicketListView, SupportTicketDetailView,
    SubscriptionListCreateView, SubscriptionDetailView,
    AppSettingsView,
    AdminTeamListView, AdminTeamDetailView,
    AdminNotificationListView, AdminNotificationMarkReadView,
    AdminNotificationMarkAllReadView, AdminNotificationDetailView,
)

urlpatterns = [
    # Dashboard
    path('dashboard/', AdminDashboardView.as_view(), name='admin-dashboard'),

    # Users
    path('users/', AdminUserListView.as_view(), name='admin-users'),

    # Equipment
    path('equipment/', AdminEquipmentListView.as_view(), name='admin-equipment'),

    # Workouts
    path('workouts/', AdminWorkoutListView.as_view(), name='admin-workouts'),

    # Scan Activity
    path('scans/volume/', AdminScanVolumeView.as_view(), name='admin-scan-volume'),
    path('scans/logs/', AdminScanLogListView.as_view(), name='admin-scan-logs'),

    # Support
    path('support/', SupportTicketListView.as_view(), name='admin-support-list'),
    path('support/<int:pk>/', SupportTicketDetailView.as_view(), name='admin-support-detail'),

    # Subscriptions
    path('subscriptions/', SubscriptionListCreateView.as_view(), name='admin-subscription-list'),
    path('subscriptions/<int:pk>/', SubscriptionDetailView.as_view(), name='admin-subscription-detail'),

    # Settings
    path('settings/', AppSettingsView.as_view(), name='admin-settings'),

    # Admin Team
    path('team/', AdminTeamListView.as_view(), name='admin-team-list'),
    path('team/<int:pk>/', AdminTeamDetailView.as_view(), name='admin-team-detail'),

    # Notifications
    path('notifications/', AdminNotificationListView.as_view(), name='admin-notifications-list'),
    path('notifications/<int:pk>/', AdminNotificationDetailView.as_view(), name='admin-notification-detail'),
    path('notifications/<int:pk>/mark-read/', AdminNotificationMarkReadView.as_view(), name='admin-notification-mark-read'),
    path('notifications/mark-all-read/', AdminNotificationMarkAllReadView.as_view(), name='admin-notification-mark-all-read'),
]
