from django.contrib import admin
from .models import (
    ScanLog, SupportTicket, Subscription, UserSubscription,
    AppSettings, AdminTeamMember, AdminNotification, UserNotification,
    AdminNotificationReceipt,
)


@admin.register(ScanLog)
class ScanLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'equipment_matched', 'confidence', 'result', 'scanned_at']
    list_filter = ['result']
    search_fields = ['user__email', 'equipment_matched']


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ['ticket_number', 'subject', 'member', 'priority', 'status', 'updated_at']
    list_filter = ['status', 'priority']
    search_fields = ['ticket_number', 'subject', 'member__email']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['title', 'tier_badge', 'monthly_price', 'yearly_price', 'google_monthly_product_id', 'google_yearly_product_id', 'is_active']


@admin.register(UserSubscription)
class UserSubscriptionAdmin(admin.ModelAdmin):
    list_display = ['user', 'plan', 'status', 'billing_cycle', 'payment_source', 'current_period_end', 'cancel_at_period_end']
    list_filter = ['status', 'billing_cycle', 'payment_source', 'cancel_at_period_end']
    search_fields = ['user__email', 'stripe_customer_id', 'stripe_subscription_id', 'google_order_id', 'google_product_id']


@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    list_display = ['app_name', 'support_email', 'maintenance_mode', 'updated_at']


@admin.register(AdminTeamMember)
class AdminTeamMemberAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'is_active', 'added_at']


@admin.register(AdminNotification)
class AdminNotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'notification_type', 'recipient', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'recipient__email']


@admin.register(UserNotification)
class UserNotificationAdmin(admin.ModelAdmin):
    list_display = ['title', 'notification_type', 'user', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'user__email']


@admin.register(AdminNotificationReceipt)
class AdminNotificationReceiptAdmin(admin.ModelAdmin):
    list_display = ['notification', 'user', 'is_read', 'read_at', 'dismissed_at']
    list_filter = ['is_read', 'dismissed_at']
    search_fields = ['notification__title', 'user__email']
