import hashlib
import logging
from datetime import datetime, timedelta
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError

from .models import Subscription, UserSubscription, InAppPurchaseTransaction
from .services import create_admin_notification, create_user_notification

logger = logging.getLogger(__name__)
User = get_user_model()


def compute_token_hash(token: str) -> str:
    """Returns SHA-256 hex digest of a purchase token or transaction identifier."""
    if not token:
        return ''
    return hashlib.sha256(token.strip().encode('utf-8')).hexdigest()


def check_cross_account_conflict(store: str, original_transaction_id: str = '', purchase_token: str = '', requesting_user=None):
    """
    Prevents account-reuse and transaction hijacking across different user accounts.
    If another user already verified this token or original_transaction_id, raise a ValidationError.
    """
    token_hash = compute_token_hash(purchase_token) if purchase_token else ''

    # Check InAppPurchaseTransaction audit table
    existing_txn = None
    if store == 'apple_app_store' and original_transaction_id:
        existing_txn = InAppPurchaseTransaction.objects.filter(
            store='apple_app_store',
            original_transaction_id=original_transaction_id
        ).exclude(user=requesting_user).first()
    elif store == 'google_play' and token_hash:
        existing_txn = InAppPurchaseTransaction.objects.filter(
            store='google_play',
            token_hash=token_hash
        ).exclude(user=requesting_user).first()

    if existing_txn:
        # Check if the subscription is still valid or owned by someone else
        other_user = existing_txn.user
        logger.warning(
            f"Cross-account purchase reuse detected! Store: {store}, "
            f"Original Txn/Hash: {original_transaction_id or token_hash}, "
            f"Attempted by: {getattr(requesting_user, 'email', None)}, "
            f"Already claimed by: {other_user.email}"
        )
        raise ValidationError(
            f"This { 'Apple App Store' if store == 'apple_app_store' else 'Google Play' } "
            f"purchase is already associated with another HYKX account ({other_user.email}). "
            f"A single store purchase cannot be linked to multiple accounts."
        )

    # Check UserSubscription table
    if store == 'apple_app_store' and original_transaction_id:
        existing_sub = UserSubscription.objects.filter(
            payment_source='apple_app_store',
            apple_original_transaction_id=original_transaction_id
        ).exclude(user=requesting_user).first()
        if existing_sub:
            raise ValidationError(
                f"This Apple App Store purchase is already registered to user {existing_sub.user.email}."
            )
    elif store == 'google_play' and purchase_token:
        existing_sub = UserSubscription.objects.filter(
            payment_source='google_play',
            google_purchase_token=purchase_token
        ).exclude(user=requesting_user).first()
        if existing_sub:
            raise ValidationError(
                f"This Google Play purchase is already registered to user {existing_sub.user.email}."
            )


def resolve_plan_from_product_id(product_id: str, store: str, billing_cycle_hint: str = 'monthly') -> tuple:
    """
    Resolves the Subscription plan and billing cycle ('monthly' or 'yearly')
    based on the store product_id or fallbacks.
    """
    billing_cycle = billing_cycle_hint
    pid_lower = product_id.lower() if product_id else ''

    if 'yearly' in pid_lower or 'annual' in pid_lower or '1y' in pid_lower:
        billing_cycle = 'yearly'
    elif 'monthly' in pid_lower or '1m' in pid_lower:
        billing_cycle = 'monthly'

    plan = None
    if store == 'google_play':
        if billing_cycle == 'yearly':
            plan = Subscription.objects.filter(google_yearly_product_id=product_id, is_active=True).first()
        else:
            plan = Subscription.objects.filter(google_monthly_product_id=product_id, is_active=True).first()
    elif store == 'apple_app_store':
        if billing_cycle == 'yearly':
            plan = Subscription.objects.filter(apple_yearly_product_id=product_id, is_active=True).first()
        else:
            plan = Subscription.objects.filter(apple_monthly_product_id=product_id, is_active=True).first()

    # Generic product match
    if not plan and product_id:
        plan = Subscription.objects.filter(
            is_active=True
        ).filter(
            models.Q(google_monthly_product_id=product_id) |
            models.Q(google_yearly_product_id=product_id) |
            models.Q(apple_monthly_product_id=product_id) |
            models.Q(apple_yearly_product_id=product_id)
        ).first()

    # Fallback default active plan
    if not plan:
        plan = Subscription.objects.filter(is_active=True).first()

    return plan, billing_cycle


def activate_user_entitlement(
    user,
    store: str,
    product_id: str,
    transaction_id: str = '',
    original_transaction_id: str = '',
    purchase_token: str = '',
    order_id: str = '',
    current_period_end: datetime = None,
    started_at: datetime = None,
    environment: str = 'production',
    auto_renew_status: bool = True,
    status_str: str = 'active',
    raw_payload: dict = None,
    plan_id: int = None
):
    """
    Central authoritative method to record verified in-app purchases
    and grant premium entitlements to a user.
    """
    from django.db import models  # imported for local queries if needed
    now = timezone.now()
    started_at = started_at or now

    # Determine plan & billing cycle
    plan = None
    if plan_id:
        plan = Subscription.objects.filter(pk=plan_id, is_active=True).first()
    if not plan:
        plan, billing_cycle = resolve_plan_from_product_id(product_id, store)
    else:
        _, billing_cycle = resolve_plan_from_product_id(product_id, store)

    # Compute default expiry if not provided
    if not current_period_end:
        period_days = 365 if billing_cycle == 'yearly' else 30
        current_period_end = started_at + timedelta(days=period_days)

    token_hash = compute_token_hash(purchase_token) if purchase_token else ''

    # Record or update InAppPurchaseTransaction audit record
    txn, created = InAppPurchaseTransaction.objects.update_or_create(
        user=user,
        store=store,
        original_transaction_id=original_transaction_id or transaction_id or order_id,
        defaults={
            'product_id': product_id,
            'transaction_id': transaction_id or order_id,
            'purchase_token': purchase_token,
            'token_hash': token_hash,
            'status': 'verified',
            'environment': environment,
            'purchase_date': started_at,
            'expires_date': current_period_end,
            'raw_payload': raw_payload or {},
        }
    )

    # Update or create UserSubscription
    user_sub, sub_created = UserSubscription.objects.update_or_create(
        user=user,
        defaults={
            'plan': plan,
            'status': status_str,
            'billing_cycle': billing_cycle,
            'payment_source': store,
            'google_purchase_token': purchase_token if store == 'google_play' else '',
            'google_order_id': order_id if store == 'google_play' else '',
            'google_product_id': product_id if store == 'google_play' else '',
            'apple_original_transaction_id': (original_transaction_id or transaction_id) if store == 'apple_app_store' else '',
            'apple_product_id': product_id if store == 'apple_app_store' else '',
            'started_at': started_at,
            'current_period_end': current_period_end,
            'cancel_at_period_end': not auto_renew_status,
            'auto_renew_status': auto_renew_status,
            'environment': environment,
            'last_verified_at': now,
        }
    )

    # Notifications
    store_name = 'Google Play' if store == 'google_play' else 'Apple App Store'
    plan_title = plan.title if plan else 'HYKX Pro'

    create_admin_notification(
        notification_type='new_subscription',
        title=f'New {store_name} Subscription',
        message=f'{user.email} activated {plan_title} ({billing_cycle}) via {store_name}.',
        link='/dashboard/subscription',
        metadata={
            'user_id': user.id,
            'plan_id': plan.id if plan else None,
            'billing_cycle': billing_cycle,
            'payment_source': store,
            'transaction_id': transaction_id or order_id,
            'original_transaction_id': original_transaction_id,
            'environment': environment,
        },
        dedupe_key=f'{store}:{original_transaction_id or order_id or purchase_token[:30] or user.id}',
    )

    create_user_notification(
        user=user,
        title=f'{store_name} Subscription Active',
        message=f'Your {plan_title} ({billing_cycle}) subscription via {store_name} is active!',
        notification_type='system',
        link='/subscriptions/my-subscription/'
    )

    logger.info(f"Granted entitlement to user {user.email} via {store} ({product_id}). Ends at: {current_period_end}")
    return user_sub, txn


def revoke_or_expire_user_entitlement(
    store: str,
    original_transaction_id: str = '',
    purchase_token: str = '',
    reason: str = 'expired',
    revocation_date: datetime = None
):
    """
    Handles subscription revocation, refund, cancellation, or expiration from webhooks.
    """
    now = timezone.now()
    revocation_date = revocation_date or now
    token_hash = compute_token_hash(purchase_token) if purchase_token else ''

    # Find audit record
    txn = None
    if store == 'apple_app_store' and original_transaction_id:
        txn = InAppPurchaseTransaction.objects.filter(
            store='apple_app_store',
            original_transaction_id=original_transaction_id
        ).first()
    elif store == 'google_play' and token_hash:
        txn = InAppPurchaseTransaction.objects.filter(
            store='google_play',
            token_hash=token_hash
        ).first()

    if txn:
        txn.status = reason
        txn.revocation_date = revocation_date
        txn.save(update_fields=['status', 'revocation_date', 'updated_at'])

    # Find UserSubscription
    user_sub = None
    if store == 'apple_app_store' and original_transaction_id:
        user_sub = UserSubscription.objects.filter(
            payment_source='apple_app_store',
            apple_original_transaction_id=original_transaction_id
        ).first()
    elif store == 'google_play' and purchase_token:
        user_sub = UserSubscription.objects.filter(
            payment_source='google_play',
            google_purchase_token=purchase_token
        ).first()

    if user_sub:
        user_sub.status = reason
        if reason in ['refunded', 'revoked']:
            user_sub.current_period_end = now
        user_sub.last_verified_at = now
        user_sub.save(update_fields=['status', 'current_period_end', 'last_verified_at', 'updated_at'])
        logger.info(f"Updated subscription for {user_sub.user.email} to {reason} via {store} webhook.")

    return user_sub
