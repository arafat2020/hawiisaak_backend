from django.contrib import admin
from django.db.models import Case, IntegerField, Value, When
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from .models import (
    ScanLog, SupportTicket, Subscription, UserSubscription,
    AppSettings, AdminTeamMember, AdminNotification, UserNotification,
    AdminNotificationReceipt,
)


class ReadOnlyAdmin(ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ScanLog)
class ScanLogAdmin(ReadOnlyAdmin):
    list_display = ['user', 'equipment_matched', 'confidence', 'result', 'scanned_at']
    list_filter = ['result', 'scanned_at']
    list_select_related = ('user',)
    search_fields = ['user__email', 'equipment_matched']


@admin.register(SupportTicket)
class SupportTicketAdmin(ModelAdmin):
    list_display = ['ticket_number', 'subject', 'member', 'priority', 'status', 'updated_at']
    list_filter = ['status', 'priority']
    search_fields = ['ticket_number', 'subject', 'member__email']
    list_select_related = ('member',)
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            queue_status=Case(
                When(status='open', then=Value(0)),
                When(status='pending', then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            ),
            queue_priority=Case(
                When(priority='high', then=Value(0)),
                When(priority='medium', then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            ),
        ).order_by('queue_status', 'queue_priority', '-updated_at', '-pk')

    def get_readonly_fields(self, request, obj=None):
        if request.user.is_superuser:
            return ('created_at', 'updated_at')
        return ('ticket_number', 'subject', 'message', 'member_reference', 'created_at', 'updated_at')

    def get_fields(self, request, obj=None):
        member = 'member' if request.user.is_superuser else 'member_reference'
        return ('ticket_number', 'subject', 'message', member, 'status', 'priority', 'created_at', 'updated_at')

    @admin.display(description='Member')
    def member_reference(self, ticket):
        member = ticket.member
        if member and not member.is_staff and not member.is_superuser:
            url = reverse('admin:authentication_user_change', args=[member.pk])
            return format_html('<a href="{}">{}</a>', url, member.email)
        return member.email if member else '—'

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser and change:
            obj.save(update_fields=['status', 'priority', 'updated_at'])
        else:
            super().save_model(request, obj, form, change)


@admin.register(Subscription)
class SubscriptionAdmin(ModelAdmin):
    list_display = ['title', 'tier_badge', 'monthly_price', 'yearly_price', 'google_monthly_product_id', 'google_yearly_product_id', 'is_active']


@admin.register(UserSubscription)
class UserSubscriptionAdmin(ReadOnlyAdmin):
    list_display = ['user', 'plan', 'status', 'billing_cycle', 'payment_source', 'current_period_end', 'cancel_at_period_end']
    list_filter = ['status', 'billing_cycle', 'payment_source', 'cancel_at_period_end']
    list_select_related = ('user', 'plan')
    exclude = ('google_purchase_token',)
    search_fields = [
        'user__email', 'stripe_customer_id', 'stripe_subscription_id',
        'google_order_id', 'google_product_id', 'apple_original_transaction_id',
    ]


@admin.register(AppSettings)
class AppSettingsAdmin(ModelAdmin):
    list_display = ['app_name', 'support_email', 'maintenance_mode', 'updated_at']


@admin.register(AdminTeamMember)
class AdminTeamMemberAdmin(ModelAdmin):
    list_display = ['user', 'role', 'is_active', 'added_at']


@admin.register(AdminNotification)
class AdminNotificationAdmin(ModelAdmin):
    list_display = ['title', 'notification_type', 'recipient', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'recipient__email']


@admin.register(UserNotification)
class UserNotificationAdmin(ModelAdmin):
    list_display = ['title', 'notification_type', 'user', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'user__email']


@admin.register(AdminNotificationReceipt)
class AdminNotificationReceiptAdmin(ModelAdmin):
    list_display = ['notification', 'user', 'is_read', 'read_at', 'dismissed_at']
    list_filter = ['is_read', 'dismissed_at']
    search_fields = ['notification__title', 'user__email']
