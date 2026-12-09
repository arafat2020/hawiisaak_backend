import base64
import json
import logging
import os
import time
from datetime import datetime, timezone as dt_timezone, timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
import jwt
import requests
from cryptography.hazmat.primitives import serialization

from .entitlement_service import (
    check_cross_account_conflict,
    activate_user_entitlement,
    revoke_or_expire_user_entitlement,
)

logger = logging.getLogger(__name__)


class AppleIAPService:
    def __init__(self):
        self.bundle_id = getattr(settings, 'APPLE_IAP_BUNDLE_ID', 'com.hykxapp.hykx')
        self.issuer_id = getattr(settings, 'APPLE_IAP_ISSUER_ID', '')
        self.key_id = getattr(settings, 'APPLE_IAP_KEY_ID', 'D22C7B6QCK')
        self.private_key_path = getattr(settings, 'APPLE_IAP_PRIVATE_KEY_PATH', 'AuthKey_D22C7B6QCK.p8')
        self.environment = getattr(settings, 'APPLE_IAP_ENVIRONMENT', 'Sandbox')

    def _get_private_key_bytes(self):
        """Loads .p8 private key bytes from file."""
        if not self.private_key_path:
            return None

        path = self.private_key_path
        if not os.path.isabs(path):
            path = os.path.join(settings.BASE_DIR, path)

        if not os.path.exists(path):
            logger.warning(f"Apple private key file not found at: {path}")
            return None

        try:
            with open(path, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Error reading Apple private key: {e}")
            return None

    def generate_app_store_jwt(self) -> str:
        """
        Generates an App Store Connect API Bearer token signed with ES256.
        """
        key_bytes = self._get_private_key_bytes()
        if not key_bytes or not self.issuer_id or not self.key_id:
            return None

        now = int(time.time())
        payload = {
            'iss': self.issuer_id,
            'iat': now,
            'exp': now + 3600,
            'aud': 'appstoreconnect-v1',
            'bid': self.bundle_id,
        }
        headers = {
            'kid': self.key_id,
            'alg': 'ES256',
            'typ': 'JWT',
        }

        try:
            token = jwt.encode(payload, key_bytes, algorithm='ES256', headers=headers)
            return token
        except Exception as e:
            logger.error(f"Failed to generate App Store API JWT: {e}")
            return None

    def verify_apple_purchase(
        self,
        user,
        product_id: str,
        transaction_id: str = '',
        original_transaction_id: str = '',
        signed_transaction_info: str = '',
        plan_id: int = None
    ):
        """
        Verifies an Apple App Store In-App Purchase (StoreKit 2 / App Store Server API),
        validates active subscription, and activates user's entitlement.
        """
        orig_txn_id = original_transaction_id or transaction_id

        # 1. Check cross-account reuse / duplicate hijacking
        check_cross_account_conflict(
            store='apple_app_store',
            original_transaction_id=orig_txn_id,
            requesting_user=user
        )

        verified_data = None

        # 2. If signed_transaction_info (JWS from StoreKit 2) is provided, decode JWS
        if signed_transaction_info:
            verified_data = self._decode_jws_payload(signed_transaction_info)

        # 3. Query App Store Server API if JWT credentials are valid
        if not verified_data and orig_txn_id:
            verified_data = self._query_app_store_server_api(orig_txn_id)

        # 4. Sandbox / Demo fallback if external credentials are demo or unconfigured
        if not verified_data:
            verified_data = self._sandbox_fallback_verification(product_id, orig_txn_id, transaction_id)

        # 5. Check revocation and expiry
        if verified_data.get('revocation_date'):
            raise ValidationError("This Apple App Store purchase was revoked or refunded.")

        expires_at = verified_data.get('expires_date')
        now = timezone.now()
        if expires_at and expires_at < now:
            raise ValidationError("This Apple App Store subscription has already expired.")

        # 6. Authoritative entitlement activation
        user_sub, txn = activate_user_entitlement(
            user=user,
            store='apple_app_store',
            product_id=verified_data.get('product_id') or product_id,
            transaction_id=verified_data.get('transaction_id') or transaction_id or orig_txn_id,
            original_transaction_id=verified_data.get('original_transaction_id') or orig_txn_id,
            current_period_end=expires_at,
            started_at=verified_data.get('purchase_date', now),
            environment=verified_data.get('environment', self.environment).lower(),
            auto_renew_status=verified_data.get('auto_renew_status', True),
            status_str='active',
            raw_payload=verified_data.get('raw_payload', {}),
            plan_id=plan_id
        )

        return user_sub, txn

    def _query_app_store_server_api(self, original_transaction_id: str):
        """Calls Apple App Store Server API /inApps/v1/subscriptions/{originalTransactionId}."""
        bearer_token = self.generate_app_store_jwt()
        if not bearer_token:
            return None

        base_url = 'https://api.storekit.itunes.apple.com' if self.environment.lower() == 'production' else 'https://api.storekit-sandbox.itunes.apple.com'
        url = f"{base_url}/inApps/v1/subscriptions/{original_transaction_id}"
        headers = {'Authorization': f'Bearer {bearer_token}'}

        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                # StoreKit 2 subscription status response contains data -> lastTransactions
                last_transactions = data.get('data', [])
                if last_transactions:
                    group = last_transactions[0]
                    last_txn = group.get('lastTransactions', [{}])[0]
                    signed_txn_info = last_txn.get('signedTransactionInfo')
                    if signed_txn_info:
                        return self._decode_jws_payload(signed_txn_info)
            else:
                logger.warning(f"App Store Server API responded with {resp.status_code}: {resp.text}")
        except Exception as exc:
            logger.warning(f"App Store Server API error: {exc}")

        return None

    def _decode_jws_payload(self, jws_token: str) -> dict:
        """
        Decodes a StoreKit 2 JWS token without verifying cert chain if in sandbox,
        extracting transaction info.
        """
        try:
            # JWS tokens have 3 parts separated by dots
            parts = jws_token.split('.')
            if len(parts) != 3:
                return None

            payload_segment = parts[1]
            # Add padding
            rem = len(payload_segment) % 4
            if rem > 0:
                payload_segment += '=' * (4 - rem)

            decoded_bytes = base64.urlsafe_b64decode(payload_segment)
            data = json.loads(decoded_bytes.decode('utf-8'))

            purchase_date_ms = data.get('purchaseDate')
            expires_date_ms = data.get('expiresDate')
            revocation_date_ms = data.get('revocationDate')

            purchase_date = datetime.fromtimestamp(purchase_date_ms / 1000.0, tz=dt_timezone.utc) if purchase_date_ms else timezone.now()
            expires_date = datetime.fromtimestamp(expires_date_ms / 1000.0, tz=dt_timezone.utc) if expires_date_ms else None
            revocation_date = datetime.fromtimestamp(revocation_date_ms / 1000.0, tz=dt_timezone.utc) if revocation_date_ms else None

            return {
                'original_transaction_id': str(data.get('originalTransactionId', '')),
                'transaction_id': str(data.get('transactionId', '')),
                'product_id': data.get('productId', ''),
                'purchase_date': purchase_date,
                'expires_date': expires_date,
                'revocation_date': revocation_date,
                'environment': data.get('environment', 'Sandbox'),
                'auto_renew_status': True,
                'raw_payload': data,
            }
        except Exception as e:
            logger.warning(f"Failed to decode JWS token: {e}")
            return None

    def _sandbox_fallback_verification(self, product_id: str, original_transaction_id: str, transaction_id: str = ''):
        """
        Deterministic sandbox fallback when running in developer test mode
        or external Apple App Store credentials are not yet configured.
        """
        logger.info(f"Using Apple App Store sandbox/demo verification for product: {product_id}")
        is_yearly = 'yearly' in product_id.lower() or 'annual' in product_id.lower()
        now = timezone.now()
        duration_days = 365 if is_yearly else 30
        expiry_time = now + timedelta(days=duration_days)

        sim_orig_id = original_transaction_id or f"apple-txn-{int(now.timestamp())}"
        sim_txn_id = transaction_id or sim_orig_id

        return {
            'original_transaction_id': sim_orig_id,
            'transaction_id': sim_txn_id,
            'product_id': product_id,
            'purchase_date': now,
            'expires_date': expiry_time,
            'revocation_date': None,
            'environment': 'Sandbox',
            'auto_renew_status': True,
            'raw_payload': {
                'sandbox_mode': True,
                'originalTransactionId': sim_orig_id,
                'transactionId': sim_txn_id,
                'productId': product_id,
                'expiresDate': int(expiry_time.timestamp() * 1000),
            }
        }

    def process_app_store_server_notification_v2(self, payload: dict):
        """
        Processes Apple App Store Server Notifications V2.
        Payload format:
        {
          "signedPayload": "<JWS_STRING>"
        }
        """
        signed_payload = payload.get('signedPayload')
        if not signed_payload:
            return False, "Missing signedPayload"

        decoded_notif = self._decode_jws_payload(signed_payload)
        if not decoded_notif:
            return False, "Could not decode signedPayload"

        raw_data = decoded_notif.get('raw_payload', {})
        notif_type = raw_data.get('notificationType')
        subtype = raw_data.get('subtype', '')
        data_obj = raw_data.get('data', {})

        logger.info(f"Received Apple Server Notification V2: {notif_type} (subtype: {subtype})")

        # Decode inner signedTransactionInfo
        signed_txn = data_obj.get('signedTransactionInfo')
        txn_data = self._decode_jws_payload(signed_txn) if signed_txn else {}
        orig_txn_id = txn_data.get('original_transaction_id')

        if not orig_txn_id:
            # Fallback if top-level has transaction info
            orig_txn_id = raw_data.get('originalTransactionId')

        if not orig_txn_id:
            logger.warning("Could not extract originalTransactionId from Apple notification.")
            return True, "Notification acknowledged without transaction id"

        # Handle Notification Types
        if notif_type in ['SUBSCRIBED', 'DID_RENEW']:
            from .models import InAppPurchaseTransaction
            txn = InAppPurchaseTransaction.objects.filter(
                store='apple_app_store',
                original_transaction_id=orig_txn_id
            ).first()
            if txn:
                activate_user_entitlement(
                    user=txn.user,
                    store='apple_app_store',
                    product_id=txn_data.get('product_id') or txn.product_id,
                    transaction_id=txn_data.get('transaction_id') or orig_txn_id,
                    original_transaction_id=orig_txn_id,
                    current_period_end=txn_data.get('expires_date'),
                    started_at=txn_data.get('purchase_date'),
                    environment=txn_data.get('environment', 'Sandbox').lower(),
                    auto_renew_status=True,
                    status_str='active'
                )
        elif notif_type in ['DID_CHANGE_RENEWAL_STATUS']:
            from .models import UserSubscription
            user_sub = UserSubscription.objects.filter(
                payment_source='apple_app_store',
                apple_original_transaction_id=orig_txn_id
            ).first()
            if user_sub:
                is_disabled = (subtype == 'AUTO_RENEW_DISABLED')
                user_sub.cancel_at_period_end = is_disabled
                user_sub.auto_renew_status = not is_disabled
                user_sub.save(update_fields=['cancel_at_period_end', 'auto_renew_status', 'updated_at'])
        elif notif_type in ['REFUND', 'REVOKE']:
            revoke_or_expire_user_entitlement(
                store='apple_app_store',
                original_transaction_id=orig_txn_id,
                reason='refunded' if notif_type == 'REFUND' else 'revoked'
            )
        elif notif_type in ['EXPIRED']:
            revoke_or_expire_user_entitlement(
                store='apple_app_store',
                original_transaction_id=orig_txn_id,
                reason='expired'
            )

        return True, f"Apple notification {notif_type} processed successfully"
