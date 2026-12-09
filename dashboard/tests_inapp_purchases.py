import base64
import json
from datetime import timedelta
from unittest.mock import patch, MagicMock

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status

from dashboard.models import Subscription, UserSubscription, InAppPurchaseTransaction

User = get_user_model()


class InAppPurchaseTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Create test users
        self.user_a = User.objects.create_user(
            email='alice@example.com',
            username='alice',
            password='Password123!',
            is_active=True,
            is_verified=True
        )
        self.user_b = User.objects.create_user(
            email='bob@example.com',
            username='bob',
            password='Password123!',
            is_active=True,
            is_verified=True
        )

        # Create active subscription plan
        self.plan = Subscription.objects.create(
            title='HYKX Pro',
            tier_badge='Pro',
            monthly_price=14.99,
            yearly_price=119.99,
            google_monthly_product_id='hykx_pro_monthly',
            google_yearly_product_id='hykx_pro_yearly',
            apple_monthly_product_id='hykx_pro_monthly',
            apple_yearly_product_id='hykx_pro_yearly',
            benefits=['All workouts', 'AI scanner', 'Progress tracking'],
            is_active=True
        )

    # ─── Google Play Verification Tests ───────────────────────────────────────────

    def test_google_play_verify_unauthenticated(self):
        """Unauthenticated requests to verify Google Play purchase must be rejected with 401."""
        response = self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'token_abc123'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_google_play_verify_missing_fields(self):
        """Missing purchase_token or product_id must be rejected with 400."""
        self.client.force_authenticate(user=self.user_a)
        response = self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('purchase_token', response.data)

    def test_google_play_verify_success(self):
        """Valid Google Play purchase token activates user subscription and creates audit transaction."""
        self.client.force_authenticate(user=self.user_a)
        response = self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'test_play_token_alice_001',
            'order_id': 'GPA.1234-5678-9012-34567'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertTrue(response.data['is_premium'])
        self.assertEqual(response.data['payment_source'], 'google_play')

        # Check database records
        self.user_a.refresh_from_db()
        self.assertTrue(self.user_a.is_premium)

        user_sub = UserSubscription.objects.get(user=self.user_a)
        self.assertEqual(user_sub.status, 'active')
        self.assertEqual(user_sub.payment_source, 'google_play')
        self.assertEqual(user_sub.google_purchase_token, 'test_play_token_alice_001')

        # Check audit trail
        txn = InAppPurchaseTransaction.objects.get(user=self.user_a, store='google_play')
        self.assertEqual(txn.status, 'verified')
        self.assertEqual(txn.product_id, 'hykx_pro_monthly')
        self.assertTrue(len(txn.token_hash) > 0)

    def test_google_play_cross_account_reuse_rejected(self):
        """Prevent Account B from reusing or hijacking Account A's Google Play purchase token."""
        # Alice verifies token
        self.client.force_authenticate(user=self.user_a)
        resp_a = self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'shared_google_token_12345',
            'order_id': 'GPA.9999-8888-7777-66666'
        }, format='json')
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)

        # Bob attempts to verify the exact same purchase token
        self.client.force_authenticate(user=self.user_b)
        resp_b = self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'shared_google_token_12345',
            'order_id': 'GPA.9999-8888-7777-66666'
        }, format='json')

        self.assertEqual(resp_b.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('already associated with another HYKX account', str(resp_b.data))
        self.user_b.refresh_from_db()
        self.assertFalse(self.user_b.is_premium)

    # ─── Apple App Store Verification Tests ───────────────────────────────────────

    def test_apple_verify_unauthenticated(self):
        """Unauthenticated requests to verify Apple purchase must be rejected with 401."""
        response = self.client.post('/api/subscriptions/apple/verify/', {
            'product_id': 'hykx_pro_monthly',
            'original_transaction_id': '1000000987654321'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_apple_verify_success(self):
        """Valid Apple App Store transaction activates subscription and creates audit record."""
        self.client.force_authenticate(user=self.user_a)
        response = self.client.post('/api/subscriptions/apple/verify/', {
            'product_id': 'hykx_pro_yearly',
            'original_transaction_id': 'apple_txn_alice_1001',
            'transaction_id': 'apple_txn_alice_1001'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertTrue(response.data['is_premium'])
        self.assertEqual(response.data['payment_source'], 'apple_app_store')

        # Check database records
        self.user_a.refresh_from_db()
        self.assertTrue(self.user_a.is_premium)

        user_sub = UserSubscription.objects.get(user=self.user_a)
        self.assertEqual(user_sub.status, 'active')
        self.assertEqual(user_sub.billing_cycle, 'yearly')
        self.assertEqual(user_sub.apple_original_transaction_id, 'apple_txn_alice_1001')

        # Check audit trail
        txn = InAppPurchaseTransaction.objects.get(user=self.user_a, store='apple_app_store')
        self.assertEqual(txn.status, 'verified')
        self.assertEqual(txn.original_transaction_id, 'apple_txn_alice_1001')

    def test_apple_cross_account_reuse_rejected(self):
        """Prevent Account B from claiming Account A's Apple original_transaction_id."""
        self.client.force_authenticate(user=self.user_a)
        resp_a = self.client.post('/api/subscriptions/apple/verify/', {
            'product_id': 'hykx_pro_monthly',
            'original_transaction_id': 'shared_apple_txn_55555'
        }, format='json')
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)

        # Bob attempts to claim the same transaction ID
        self.client.force_authenticate(user=self.user_b)
        resp_b = self.client.post('/api/subscriptions/apple/verify/', {
            'product_id': 'hykx_pro_monthly',
            'original_transaction_id': 'shared_apple_txn_55555'
        }, format='json')

        self.assertEqual(resp_b.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('already associated with another HYKX account', str(resp_b.data))
        self.user_b.refresh_from_db()
        self.assertFalse(self.user_b.is_premium)

    # ─── Restore Purchases Tests ──────────────────────────────────────────────────

    def test_restore_purchases_success(self):
        """Restore purchases endpoint reconciles previous store purchases and grants premium."""
        self.client.force_authenticate(user=self.user_a)
        response = self.client.post('/api/subscriptions/restore/', {
            'purchases': [
                {
                    'store': 'google_play',
                    'product_id': 'hykx_pro_monthly',
                    'purchase_token': 'restore_token_alice_999',
                    'transaction_id': 'GPA.restore-123'
                }
            ]
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertTrue(response.data['is_premium'])
        self.assertEqual(response.data['restored_count'], 1)

        self.user_a.refresh_from_db()
        self.assertTrue(self.user_a.is_premium)

    def test_restore_purchases_cross_account_conflict_handled(self):
        """Restore purchases detects and ignores items owned by another account without granting access."""
        # Alice owns token
        self.client.force_authenticate(user=self.user_a)
        self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'exclusive_alice_token_777'
        }, format='json')

        # Bob tries to restore Alice's token
        self.client.force_authenticate(user=self.user_b)
        response = self.client.post('/api/subscriptions/restore/', {
            'purchases': [
                {
                    'store': 'google_play',
                    'product_id': 'hykx_pro_monthly',
                    'purchase_token': 'exclusive_alice_token_777'
                }
            ]
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['restored_count'], 0)
        self.assertFalse(response.data['is_premium'])
        self.user_b.refresh_from_db()
        self.assertFalse(self.user_b.is_premium)

    # ─── Webhooks & Lifecycle Tests ───────────────────────────────────────────────

    def test_google_play_rtdn_webhook_cancellation_and_revocation(self):
        """Google Play Pub/Sub RTDN webhook handles cancellation and revocation."""
        # Alice has an active Google Play subscription
        self.client.force_authenticate(user=self.user_a)
        self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'rtdn_test_token_alice_456'
        }, format='json')

        # 1. Simulate Google Pub/Sub sending CANCELED (type 3)
        cancel_event = {
            'version': '1.0',
            'packageName': 'com.hykx.app',
            'eventTimeMillis': 1700000000000,
            'subscriptionNotification': {
                'version': '1.0',
                'notificationType': 3,  # CANCELED
                'purchaseToken': 'rtdn_test_token_alice_456',
                'subscriptionId': 'hykx_pro_monthly'
            }
        }
        encoded_data = base64.b64encode(json.dumps(cancel_event).encode('utf-8')).decode('utf-8')
        pubsub_payload = {
            'message': {
                'data': encoded_data,
                'messageId': 'msg-12345',
                'publishTime': '2026-11-02T10:00:00Z'
            }
        }

        resp = self.client.post('/api/subscriptions/google-play/webhook/', pubsub_payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        sub = UserSubscription.objects.get(user=self.user_a)
        self.assertTrue(sub.cancel_at_period_end)
        self.assertFalse(sub.auto_renew_status)

        # 2. Simulate Google Pub/Sub sending REVOKED (type 12)
        revoke_event = {
            'version': '1.0',
            'packageName': 'com.hykx.app',
            'eventTimeMillis': 1700000001000,
            'subscriptionNotification': {
                'version': '1.0',
                'notificationType': 12,  # REVOKED
                'purchaseToken': 'rtdn_test_token_alice_456',
                'subscriptionId': 'hykx_pro_monthly'
            }
        }
        encoded_revoke = base64.b64encode(json.dumps(revoke_event).encode('utf-8')).decode('utf-8')
        resp_revoke = self.client.post('/api/subscriptions/google-play/webhook/', {
            'message': {'data': encoded_revoke, 'messageId': 'msg-revoke'}
        }, format='json')
        self.assertEqual(resp_revoke.status_code, status.HTTP_200_OK)

        sub.refresh_from_db()
        self.assertEqual(sub.status, 'revoked')
        self.user_a.refresh_from_db()
        self.assertFalse(self.user_a.is_premium)

    def test_apple_server_notifications_v2_webhook_refund(self):
        """Apple Server Notification V2 webhook handles REFUND and revokes access."""
        # Alice has an active Apple subscription
        self.client.force_authenticate(user=self.user_a)
        self.client.post('/api/subscriptions/apple/verify/', {
            'product_id': 'hykx_pro_monthly',
            'original_transaction_id': 'apple_webhook_txn_123'
        }, format='json')

        # Craft mock JWS token payload for Apple V2 Notification
        header_b64 = base64.urlsafe_b64encode(json.dumps({'alg': 'ES256'}).encode('utf-8')).decode('utf-8').rstrip('=')
        payload_data = {
            'notificationType': 'REFUND',
            'subtype': '',
            'originalTransactionId': 'apple_webhook_txn_123',
            'data': {}
        }
        payload_b64 = base64.urlsafe_b64encode(json.dumps(payload_data).encode('utf-8')).decode('utf-8').rstrip('=')
        mock_signed_payload = f"{header_b64}.{payload_b64}.mock_signature"

        resp = self.client.post('/api/subscriptions/apple/webhook/', {
            'signedPayload': mock_signed_payload
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        sub = UserSubscription.objects.get(user=self.user_a)
        self.assertEqual(sub.status, 'refunded')
        self.user_a.refresh_from_db()
        self.assertFalse(self.user_a.is_premium)

    # ─── Status Endpoint Tests ────────────────────────────────────────────────────

    def test_subscription_status_endpoint(self):
        """GET /api/subscriptions/status/ reflects accurate entitlements for free vs premium users."""
        self.client.force_authenticate(user=self.user_b)
        # Free user
        resp_free = self.client.get('/api/subscriptions/status/')
        self.assertEqual(resp_free.status_code, status.HTTP_200_OK)
        self.assertFalse(resp_free.data['is_premium'])
        self.assertIn('free_workouts', resp_free.data['entitlements'])
        self.assertNotIn('ai_equipment_scanner', resp_free.data['entitlements'])

        # Alice is premium
        self.client.force_authenticate(user=self.user_a)
        self.client.post('/api/subscriptions/google-play/verify/', {
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'status_alice_token_111'
        }, format='json')

        resp_prem = self.client.get('/api/subscriptions/status/')
        self.assertEqual(resp_prem.status_code, status.HTTP_200_OK)
        self.assertTrue(resp_prem.data['is_premium'])
        self.assertIn('ai_equipment_scanner', resp_prem.data['entitlements'])
        self.assertIn('bespoke_workout_plans', resp_prem.data['entitlements'])
