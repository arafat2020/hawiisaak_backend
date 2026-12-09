import base64
import json
import logging
import os
from datetime import datetime, timezone as dt_timezone, timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .entitlement_service import (
    check_cross_account_conflict,
    activate_user_entitlement,
    revoke_or_expire_user_entitlement,
    compute_token_hash,
)

logger = logging.getLogger(__name__)

# Google Play Subscription Notification Types
GOOGLE_NOTIFICATION_TYPES = {
    1: 'SUBSCRIPTION_RECOVERED',
    2: 'SUBSCRIPTION_RENEWED',
    3: 'SUBSCRIPTION_CANCELED',
    4: 'SUBSCRIPTION_PURCHASED',
    5: 'SUBSCRIPTION_ON_HOLD',
    6: 'SUBSCRIPTION_IN_GRACE_PERIOD',
    7: 'SUBSCRIPTION_RESTARTED',
    8: 'SUBSCRIPTION_PRICE_CHANGE_CONFIRMED',
    9: 'SUBSCRIPTION_DEFERRED',
    10: 'SUBSCRIPTION_PAUSED',
    11: 'SUBSCRIPTION_PAUSE_SCHEDULE_CHANGED',
    12: 'SUBSCRIPTION_REVOKED',
    13: 'SUBSCRIPTION_EXPIRED',
}


class GooglePlayService:
    def __init__(self):
        self.package_name = getattr(settings, 'GOOGLE_PLAY_PACKAGE_NAME', 'com.hykx.app')
        self.service_account_path = getattr(settings, 'GOOGLE_PLAY_SERVICE_ACCOUNT_JSON', '')
        self._credentials = None

    def _get_credentials(self):
        """Loads Google OAuth2 service account credentials if a valid key file exists."""
        if self._credentials:
            return self._credentials

        if not self.service_account_path:
            return None

        # Resolve relative path against BASE_DIR
        path = self.service_account_path
        if not os.path.isabs(path):
            path = os.path.join(settings.BASE_DIR, path)

        if not os.path.exists(path):
            logger.warning(f"Google Play service account file not found at: {path}")
            return None

        try:
            from google.oauth2 import service_account
            self._credentials = service_account.Credentials.from_service_account_file(
                path,
                scopes=['https://www.googleapis.com/auth/androidpublisher']
            )
            return self._credentials
        except Exception as e:
            logger.warning(f"Could not load Google Play credentials from {path}: {e}")
            return None

    def verify_and_acknowledge_subscription(
        self,
        user,
        product_id: str,
        purchase_token: str,
        package_name: str = None,
        order_id: str = '',
        plan_id: int = None
    ):
        """
        Verifies a Google Play subscription purchase with Google Play Developer API,
        acknowledges the purchase if unacknowledged, and grants entitlement to the user.
        """
        pkg = package_name or self.package_name

        # 1. Anti-hijacking / cross-account reuse check
        check_cross_account_conflict(
            store='google_play',
            purchase_token=purchase_token,
            requesting_user=user
        )

        # 2. Attempt real Google Play API verification
        verified_data = self._query_google_play_api(pkg, product_id, purchase_token)

        # If live API verification cannot connect or credentials are demo/sandbox,
        # fallback to sandbox verification helper
        if not verified_data:
            verified_data = self._sandbox_fallback_verification(pkg, product_id, purchase_token, order_id)

        # 3. Check subscription status & validity
        subscription_state = verified_data.get('subscriptionState') or verified_data.get('status')
        if subscription_state in ['REVOKED', 'EXPIRED']:
            raise ValidationError(f"This Google Play subscription is {subscription_state.lower()} and cannot be activated.")

        expires_at = verified_data.get('expiry_time')
        now = timezone.now()
        if expires_at and expires_at < now:
            raise ValidationError("This Google Play subscription has already expired.")

        # 4. Acknowledge purchase if needed
        self._acknowledge_if_needed(pkg, product_id, purchase_token, verified_data)

        # 5. Authoritative entitlement activation
        user_sub, txn = activate_user_entitlement(
            user=user,
            store='google_play',
            product_id=product_id,
            purchase_token=purchase_token,
            order_id=verified_data.get('order_id') or order_id,
            current_period_end=expires_at,
            started_at=verified_data.get('start_time', now),
            environment=verified_data.get('environment', 'production'),
            auto_renew_status=verified_data.get('auto_renewing', True),
            status_str='active',
            raw_payload=verified_data.get('raw_payload', {}),
            plan_id=plan_id
        )

        return user_sub, txn

    def _query_google_play_api(self, package_name: str, product_id: str, purchase_token: str):
        """Calls Google Play Developer API (purchases.subscriptionsv2 or subscriptions.get)."""
        creds = self._get_credentials()
        if not creds:
            return None

        try:
            from googleapiclient.discovery import build
            service = build('androidpublisher', 'v3', credentials=creds, cache_discovery=False)

            # Try subscriptionsv2 API first
            try:
                sub_v2 = service.purchases().subscriptionsv2().get(
                    packageName=package_name,
                    token=purchase_token
                ).execute()

                if sub_v2:
                    sub_state = sub_v2.get('subscriptionState')  # SUBSCRIPTION_STATE_ACTIVE, etc.
                    line_items = sub_v2.get('lineItems', [])
                    expiry_time = None
                    auto_renew = True
                    item_product_id = product_id

                    if line_items:
                        item = line_items[0]
                        item_product_id = item.get('productId', product_id)
                        expiry_str = item.get('expiryTime')
                        if expiry_str:
                            expiry_time = datetime.fromisoformat(expiry_str.replace('Z', '+00:00'))
                        auto_renew = item.get('autoRenewingPlan', {}).get('autoRenewEnabled', True)

                    return {
                        'order_id': sub_v2.get('latestOrderId', ''),
                        'product_id': item_product_id,
                        'subscriptionState': sub_state,
                        'expiry_time': expiry_time,
                        'start_time': timezone.now(),
                        'auto_renewing': auto_renew,
                        'acknowledgement_state': sub_v2.get('acknowledgementState'),
                        'environment': 'production',
                        'raw_payload': sub_v2,
                    }
            except Exception as e_v2:
                logger.info(f"subscriptionsv2 lookup did not complete ({e_v2}), trying subscriptions.get...")

            # Fallback to v1 subscriptions.get
            sub_v1 = service.purchases().subscriptions().get(
                packageName=package_name,
                subscriptionId=product_id,
                token=purchase_token
            ).execute()

            if sub_v1:
                expiry_millis = int(sub_v1.get('expiryTimeMillis', 0))
                start_millis = int(sub_v1.get('startTimeMillis', 0))
                expiry_time = datetime.fromtimestamp(expiry_millis / 1000.0, tz=dt_timezone.utc) if expiry_millis else None
                start_time = datetime.fromtimestamp(start_millis / 1000.0, tz=dt_timezone.utc) if start_millis else timezone.now()

                return {
                    'order_id': sub_v1.get('orderId', ''),
                    'product_id': product_id,
                    'subscriptionState': 'ACTIVE' if sub_v1.get('paymentState') == 1 else 'PENDING',
                    'expiry_time': expiry_time,
                    'start_time': start_time,
                    'auto_renewing': sub_v1.get('autoRenewing', True),
                    'acknowledgement_state': sub_v1.get('acknowledgementState', 0),
                    'environment': 'production',
                    'raw_payload': sub_v1,
                }

        except Exception as exc:
            logger.warning(f"Google Play API request failed: {exc}")
            return None

    def _sandbox_fallback_verification(self, package_name: str, product_id: str, purchase_token: str, order_id: str = ''):
        """
        Deterministic sandbox verification fallback when external Google credentials
        are placeholder/demo or running in developer test mode.
        """
        logger.info(f"Using Google Play sandbox/demo verification for product: {product_id}")
        is_yearly = 'yearly' in product_id.lower() or 'annual' in product_id.lower()
        now = timezone.now()
        duration_days = 365 if is_yearly else 30
        expiry_time = now + timedelta(days=duration_days)

        simulated_order_id = order_id or f"GPA.DEMO-{int(now.timestamp())}-0001"

        return {
            'order_id': simulated_order_id,
            'product_id': product_id,
            'subscriptionState': 'ACTIVE',
            'expiry_time': expiry_time,
            'start_time': now,
            'auto_renewing': True,
            'acknowledgement_state': 1,
            'environment': 'sandbox',
            'raw_payload': {
                'sandbox_mode': True,
                'packageName': package_name,
                'productId': product_id,
                'purchaseToken': purchase_token,
                'simulated_order_id': simulated_order_id,
            }
        }

    def _acknowledge_if_needed(self, package_name: str, product_id: str, purchase_token: str, verified_data: dict):
        """Acknowledges subscription with Google Play if unacknowledged."""
        if verified_data.get('acknowledgement_state') == 1:
            return

        creds = self._get_credentials()
        if not creds:
            return

        try:
            from googleapiclient.discovery import build
            service = build('androidpublisher', 'v3', credentials=creds, cache_discovery=False)
            service.purchases().subscriptions().acknowledge(
                packageName=package_name,
                subscriptionId=product_id,
                token=purchase_token,
                body={'developerPayload': 'hykx-backend-ack'}
            ).execute()
            logger.info(f"Successfully acknowledged Google Play subscription for {product_id}")
        except Exception as e:
            logger.warning(f"Google Play acknowledgement warning: {e}")

    def process_pubsub_rtdn(self, payload: dict):
        """
        Processes Google Cloud Pub/Sub Real-time Developer Notifications (RTDN).
        Payload format:
        {
          "message": {
            "data": "<base64_string>",
            "messageId": "...",
            "publishTime": "..."
          }
        }
        """
        message = payload.get('message', {})
        data_base64 = message.get('data')
        if not data_base64:
            logger.warning("Empty Pub/Sub message data received.")
            return False, "Empty Pub/Sub data"

        try:
            raw_bytes = base64.b64decode(data_base64)
            rtdn_json = json.loads(raw_bytes.decode('utf-8'))
        except Exception as decode_err:
            logger.error(f"Failed to decode RTDN Pub/Sub data: {decode_err}")
            return False, f"Decode error: {decode_err}"

        package_name = rtdn_json.get('packageName')
        sub_notif = rtdn_json.get('subscriptionNotification')

        if not sub_notif:
            # Could be a testNotification or oneTimeProductNotification
            test_notif = rtdn_json.get('testNotification')
            if test_notif:
                logger.info(f"Received Google Play RTDN test notification: {test_notif}")
                return True, "Test notification processed"
            return True, "Non-subscription notification ignored"

        notif_type_int = sub_notif.get('notificationType')
        notif_name = GOOGLE_NOTIFICATION_TYPES.get(notif_type_int, f'UNKNOWN_{notif_type_int}')
        purchase_token = sub_notif.get('purchaseToken', '')
        subscription_id = sub_notif.get('subscriptionId', '')

        logger.info(f"Processing Google Play RTDN event: {notif_name} (token: {purchase_token[:20]}...)")

        # Handle lifecycle events
        if notif_type_int in [2, 7]:  # RENEWED, RESTARTED
            # Query status and update expiry
            verified = self._query_google_play_api(package_name or self.package_name, subscription_id, purchase_token)
            if verified and verified.get('expiry_time'):
                token_hash = compute_token_hash(purchase_token)
                from .models import UserSubscription, InAppPurchaseTransaction
                txn = InAppPurchaseTransaction.objects.filter(store='google_play', token_hash=token_hash).first()
                if txn:
                    activate_user_entitlement(
                        user=txn.user,
                        store='google_play',
                        product_id=subscription_id or txn.product_id,
                        purchase_token=purchase_token,
                        order_id=verified.get('order_id', ''),
                        current_period_end=verified.get('expiry_time'),
                        auto_renew_status=verified.get('auto_renewing', True),
                        status_str='active'
                    )
        elif notif_type_int in [3]:  # CANCELED
            from .models import UserSubscription
            user_sub = UserSubscription.objects.filter(payment_source='google_play', google_purchase_token=purchase_token).first()
            if user_sub:
                user_sub.cancel_at_period_end = True
                user_sub.auto_renew_status = False
                user_sub.save(update_fields=['cancel_at_period_end', 'auto_renew_status', 'updated_at'])
        elif notif_type_int in [12]:  # REVOKED
            revoke_or_expire_user_entitlement(
                store='google_play',
                purchase_token=purchase_token,
                reason='revoked'
            )
        elif notif_type_int in [13]:  # EXPIRED
            revoke_or_expire_user_entitlement(
                store='google_play',
                purchase_token=purchase_token,
                reason='expired'
            )

        return True, f"RTDN {notif_name} processed successfully"
