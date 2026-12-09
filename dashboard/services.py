import logging

from django.contrib.auth import get_user_model
from django.db.models import Q

logger = logging.getLogger(__name__)


def _active_admin_users():
    User = get_user_model()
    return User.objects.filter(is_staff=True, is_active=True).filter(
        Q(admin_profile__isnull=True) | Q(admin_profile__is_active=True)
    )


def ensure_admin_notification_receipts(user):
    from dashboard.models import AdminNotification, AdminNotificationReceipt

    notification_ids = AdminNotification.objects.filter(
        Q(recipient=user) | Q(recipient__isnull=True)
    ).values_list('id', flat=True)
    existing_ids = set(
        AdminNotificationReceipt.objects.filter(
            user=user,
            notification_id__in=notification_ids,
        ).values_list('notification_id', flat=True)
    )
    AdminNotificationReceipt.objects.bulk_create(
        [
            AdminNotificationReceipt(
                notification=notification,
                user=user,
                is_read=notification.is_read,
                read_at=notification.read_at,
            )
            for notification in AdminNotification.objects.filter(id__in=notification_ids)
            if notification.id not in existing_ids
        ],
        ignore_conflicts=True,
    )


def create_admin_notification(
    notification_type,
    title,
    message,
    link='',
    metadata=None,
    recipient=None,
    dedupe_key=None,
):
    """
    Creates an admin notification without disrupting the primary request flow.
    Supports:
      - 'new_user_registration': Athlete registered & verified
      - 'new_subscription': User upgraded to paid subscription
      - 'subscription_cancelled': User cancelled subscription
      - 'low_confidence_scan': AI scan was low confidence or failed
      - 'support_ticket_created': New support request submitted
      - 'system_alert': Critical platform/system alert
    """
    try:
        from dashboard.models import AdminNotification, AdminNotificationReceipt

        notification_metadata = dict(metadata or {})
        if dedupe_key:
            notification_metadata['dedupe_key'] = dedupe_key
            existing = AdminNotification.objects.filter(
                notification_type=notification_type,
                metadata__dedupe_key=dedupe_key,
            ).first()
            if existing:
                return existing

        notification = AdminNotification.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link,
            metadata=notification_metadata,
        )
        recipients = [recipient] if recipient else list(_active_admin_users())
        AdminNotificationReceipt.objects.bulk_create(
            [
                AdminNotificationReceipt(notification=notification, user=user)
                for user in recipients
            ],
            ignore_conflicts=True,
        )
        return notification
    except Exception as e:
        logger.error(f"Failed to create admin notification: {e}", exc_info=True)
        return None


def create_user_notification(user, title, message, notification_type='offer', link='', metadata=None):
    """
    Creates an in-app notification for a specific user (or broadcast if user=None).
    """
    try:
        from dashboard.models import UserNotification
        notification = UserNotification.objects.create(
            user=user,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link,
            metadata=metadata or {},
        )
        return notification
    except Exception as e:
        logger.error(f"Failed to create user notification: {e}", exc_info=True)
        return None

