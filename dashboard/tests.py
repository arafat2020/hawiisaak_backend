from django.contrib.auth.models import Group
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch, MagicMock
from rest_framework.test import APIClient
from rest_framework import status

from .models import (
    Subscription, UserSubscription, AdminNotification, AdminNotificationReceipt,
    AdminTeamMember, SupportTicket,
)
from .services import create_admin_notification

User = get_user_model()


class SubscriptionAndStripeFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='subuser@example.com',
            username='subuser',
            password='Password123!',
            is_active=True
        )
        self.client.force_authenticate(user=self.user)

        self.plan_monthly = Subscription.objects.create(
            title='Pro Monthly',
            tier_badge='POPULAR',
            cta_label='Get Pro',
            subtitle='Unlimited workouts and AI scans',
            benefits=['Unlimited AI Equipment Scans', 'Guided Workouts', 'Analytics'],
            monthly_price=9.99,
            monthly_billing_note='$9.99 billed monthly',
            yearly_price=99.99,
            yearly_billing_note='$99.99 billed yearly',
            yearly_save_badge='Save 17%',
            is_active=True,
        )

        self.plan_inactive = Subscription.objects.create(
            title='Old Tier',
            monthly_price=4.99,
            is_active=False
        )

    def test_01_public_subscription_plans_list(self):
        """Verify GET /api/subscriptions/plans/ returns only active plans."""
        resp = self.client.get('/api/subscriptions/plans/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)
        self.assertGreaterEqual(len(resp.data), 1)
        titles = [p['title'] for p in resp.data]
        self.assertIn('Pro Monthly', titles)
        self.assertNotIn('Old Tier', titles)
        target = next(p for p in resp.data if p['title'] == 'Pro Monthly')
        self.assertEqual(float(target['monthly_price']), 9.99)
        self.assertEqual(target['tier_badge'], 'POPULAR')
        self.assertEqual(target['currency'], 'usd')
        self.assertEqual(target['currency_symbol'], '$')

    def test_02_my_subscription_status_unsubscribed(self):
        """Verify GET /api/subscriptions/my-subscription/ when user has no active subscription."""
        resp = self.client.get('/api/subscriptions/my-subscription/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data['has_subscription'])
        self.assertEqual(resp.data['status'], 'none')
        self.assertIsNone(resp.data['subscription'])

    def test_03_my_subscription_status_active(self):
        """Verify GET /api/subscriptions/my-subscription/ when user has an active subscription."""
        future_date = timezone.now() + timedelta(days=30)
        UserSubscription.objects.create(
            user=self.user,
            plan=self.plan_monthly,
            status='active',
            billing_cycle='monthly',
            stripe_customer_id='cus_test_123',
            stripe_subscription_id='sub_test_123',
            current_period_end=future_date
        )

        resp = self.client.get('/api/subscriptions/my-subscription/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['has_subscription'])
        self.assertEqual(resp.data['status'], 'active')
        self.assertTrue(resp.data['is_valid'])
        self.assertIsNotNone(resp.data['subscription'])
        self.assertEqual(resp.data['subscription']['plan_title'], 'Pro Monthly')

    @patch('dashboard.stripe_service.StripeService.create_checkout_session')
    def test_04_create_checkout_session(self, mock_create_checkout):
        """Verify POST /api/subscriptions/checkout/ initializes a checkout session."""
        mock_session = MagicMock()
        mock_session.url = 'https://checkout.stripe.com/c/pay/cs_test_abc123'
        mock_session.id = 'cs_test_abc123'
        mock_create_checkout.return_value = mock_session

        payload = {
            'plan_id': self.plan_monthly.id,
            'billing_cycle': 'monthly',
            'success_url': 'https://hawiisaac.com/success',
            'cancel_url': 'https://hawiisaac.com/cancel'
        }
        resp = self.client.post('/api/subscriptions/checkout/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['checkout_url'], 'https://checkout.stripe.com/c/pay/cs_test_abc123')
        self.assertEqual(resp.data['session_id'], 'cs_test_abc123')
        self.assertIn('publishable_key', resp.data)

    @patch('dashboard.stripe_service.StripeService.create_payment_sheet')
    def test_05_create_mobile_payment_sheet(self, mock_payment_sheet):
        """Verify POST /api/subscriptions/checkout/ with payment_sheet=True."""
        mock_payment_sheet.return_value = {
            'paymentIntent': 'pi_test_secret_123',
            'ephemeralKey': 'ek_test_secret_123',
            'customer': 'cus_test_123',
            'publishableKey': 'pk_test_123',
        }
        payload = {
            'plan_id': self.plan_monthly.id,
            'billing_cycle': 'yearly',
            'payment_sheet': True,
        }
        resp = self.client.post('/api/subscriptions/checkout/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['paymentIntent'], 'pi_test_secret_123')
        self.assertEqual(resp.data['customer'], 'cus_test_123')

    @patch('dashboard.stripe_service.StripeService.cancel_subscription')
    def test_06_cancel_subscription(self, mock_cancel):
        """Verify POST /api/subscriptions/cancel/ schedules cancellation."""
        sub = UserSubscription.objects.create(
            user=self.user,
            plan=self.plan_monthly,
            status='active',
            cancel_at_period_end=True,
            current_period_end=timezone.now() + timedelta(days=15)
        )
        mock_cancel.return_value = (sub, None)

        resp = self.client.post('/api/subscriptions/cancel/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['cancel_at_period_end'])

    def test_07_stripe_webhook_checkout_completed(self):
        """Verify webhook handles checkout.session.completed and activates user subscription."""
        event_payload = {
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_session_xyz',
                    'customer': 'cus_new_456',
                    'subscription': 'sub_new_789',
                    'client_reference_id': str(self.user.id),
                    'metadata': {
                        'user_id': str(self.user.id),
                        'plan_id': str(self.plan_monthly.id),
                        'billing_cycle': 'monthly',
                    }
                }
            }
        }

        # Clear authentication (webhook is public)
        self.client.force_authenticate(user=None)
        resp = self.client.post(
            '/api/subscriptions/webhook/',
            data=event_payload,
            format='json'
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['status'], 'success')

        # Verify UserSubscription created in DB
        user_sub = UserSubscription.objects.get(user=self.user)
        self.assertEqual(user_sub.status, 'active')
        self.assertEqual(user_sub.plan, self.plan_monthly)
        self.assertEqual(user_sub.stripe_customer_id, 'cus_new_456')
        self.assertEqual(user_sub.stripe_subscription_id, 'sub_new_789')
        self.assertTrue(user_sub.is_valid)

    def test_08_stripe_webhook_subscription_deleted(self):
        """Verify webhook handles customer.subscription.deleted."""
        UserSubscription.objects.create(
            user=self.user,
            plan=self.plan_monthly,
            status='active',
            stripe_subscription_id='sub_to_delete_123'
        )

        event_payload = {
            'type': 'customer.subscription.deleted',
            'data': {
                'object': {
                    'id': 'sub_to_delete_123'
                }
            }
        }

        self.client.force_authenticate(user=None)
        resp = self.client.post(
            '/api/subscriptions/webhook/',
            data=event_payload,
            format='json'
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        user_sub = UserSubscription.objects.get(user=self.user)
        self.assertEqual(user_sub.status, 'canceled')
        self.assertFalse(user_sub.is_valid)

    @patch('dashboard.stripe_service.StripeService.subscribe_with_payment_method')
    def test_09_direct_subscribe_custom_card(self, mock_subscribe):
        """Verify POST /api/subscriptions/subscribe/ activates plan via payment_method_id (Figma Screen 5)."""
        future_date = timezone.now() + timedelta(days=365)
        user_sub = UserSubscription.objects.create(
            user=self.user,
            plan=self.plan_monthly,
            status='active',
            billing_cycle='yearly',
            stripe_customer_id='cus_test_direct',
            stripe_subscription_id='sub_test_direct',
            current_period_end=future_date,
        )
        mock_subscribe.return_value = {
            'success': True,
            'status': 'active',
            'requires_action': False,
            'client_secret': None,
            'stripe_subscription_id': 'sub_test_direct',
            'user_subscription': user_sub,
        }

        payload = {
            'plan_id': self.plan_monthly.id,
            'billing_cycle': 'yearly',
            'payment_method_id': 'pm_card_visa',
            'save_card': True,
        }
        resp = self.client.post('/api/subscriptions/subscribe/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['success'])
        self.assertEqual(resp.data['status'], 'active')
        self.assertFalse(resp.data['requires_action'])
        self.assertIn('subscription', resp.data)
        self.assertEqual(resp.data['subscription']['status'], 'active')

    def test_10_webhook_payment_intent_succeeded(self):
        """Verify webhook handles payment_intent.succeeded and activates subscription."""
        event_payload = {
            'type': 'payment_intent.succeeded',
            'data': {
                'object': {
                    'id': 'pi_test_intent_123',
                    'customer': 'cus_intent_456',
                    'metadata': {
                        'user_id': str(self.user.id),
                        'plan_id': str(self.plan_monthly.id),
                        'billing_cycle': 'yearly',
                    }
                }
            }
        }

        self.client.force_authenticate(user=None)
        resp = self.client.post(
            '/api/subscriptions/webhook/',
            data=event_payload,
            format='json'
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        user_sub = UserSubscription.objects.get(user=self.user)
        self.assertEqual(user_sub.status, 'active')
        self.assertEqual(user_sub.billing_cycle, 'yearly')
        self.assertTrue(user_sub.is_valid)

    def test_11_verify_google_play_iap(self):
        """Verify POST /api/subscriptions/google-play/verify/ activates subscription for Android app."""
        payload = {
            'plan_id': self.plan_monthly.id,
            'billing_cycle': 'monthly',
            'product_id': 'hykx_pro_monthly',
            'purchase_token': 'test_token_abc_123',
            'order_id': 'GPA.1234-5678-9012-34567',
            'package_name': 'com.hykxapp.hykx',
        }
        resp = self.client.post('/api/subscriptions/google-play/verify/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['success'])
        self.assertEqual(resp.data['status'], 'active')
        self.assertEqual(resp.data['payment_source'], 'google_play')

        user_sub = UserSubscription.objects.get(user=self.user)
        self.assertEqual(user_sub.payment_source, 'google_play')
        self.assertEqual(user_sub.google_product_id, 'hykx_pro_monthly')
        self.assertEqual(user_sub.google_order_id, 'GPA.1234-5678-9012-34567')
        self.assertTrue(user_sub.is_valid)


class AdminNotificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            email='admin@example.com',
            username='adminuser',
            password='Password123!',
            is_staff=True,
            is_active=True
        )
        self.admin_user.groups.add(Group.objects.get(name='HYKX Legacy API'))
        self.regular_user = User.objects.create_user(
            email='athlete@example.com',
            username='athleteuser',
            password='Password123!',
            is_staff=False,
            is_active=True
        )

        # Create sample notifications
        self.notif1 = create_admin_notification(
            notification_type='new_user_registration',
            title='New User Registered',
            message='Athlete athleteuser verified account.',
            link='/admin/users/1/',
            metadata={'user_id': 1}
        )
        self.notif2 = create_admin_notification(
            notification_type='new_subscription',
            title='New Subscription',
            message='User subscribed to Pro Monthly.',
            link='/admin/subscriptions/'
        )
        self.notif3 = create_admin_notification(
            notification_type='low_confidence_scan',
            title='Low Confidence AI Scan',
            message='Scan #101 had 45% confidence.',
            link='/admin/scans/101/'
        )

    def test_01_service_creates_notification(self):
        """Verify create_admin_notification creates notification correctly with defaults."""
        notif = create_admin_notification(
            notification_type='system_alert',
            title='High Memory Usage',
            message='Server memory reached 90% threshold.'
        )
        self.assertIsNotNone(notif)
        self.assertEqual(notif.notification_type, 'system_alert')
        self.assertEqual(notif.title, 'High Memory Usage')
        self.assertFalse(notif.is_read)
        self.assertIsNone(notif.read_at)
        self.assertEqual(notif.metadata, {})

    def test_02_notifications_list_permissions(self):
        """Verify only staff users can access GET /api/admin-panel/notifications/."""
        # Anonymous
        resp = self.client.get('/api/admin-panel/notifications/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Non-staff user
        self.client.force_authenticate(user=self.regular_user)
        resp = self.client.get('/api/admin-panel/notifications/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Staff user
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.get('/api/admin-panel/notifications/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('unread_count', resp.data)
        self.assertEqual(resp.data['unread_count'], 3)
        self.assertEqual(resp.data['count'], 3)
        self.assertEqual(len(resp.data['results']), 3)

    def test_03_notifications_filter_is_read(self):
        """Verify filtering by is_read query param."""
        # Mark one notification as read
        receipt = AdminNotificationReceipt.objects.get(notification=self.notif1, user=self.admin_user)
        receipt.is_read = True
        receipt.read_at = timezone.now()
        receipt.save(update_fields=['is_read', 'read_at'])

        self.client.force_authenticate(user=self.admin_user)

        # Filter is_read=false
        resp = self.client.get('/api/admin-panel/notifications/?is_read=false')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 2)
        self.assertEqual(resp.data['unread_count'], 2)
        for item in resp.data['results']:
            self.assertFalse(item['is_read'])

        # Filter is_read=true
        resp = self.client.get('/api/admin-panel/notifications/?is_read=true')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 1)
        self.assertTrue(resp.data['results'][0]['is_read'])

    def test_04_notifications_filter_type(self):
        """Verify filtering by notification_type query param."""
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.get('/api/admin-panel/notifications/?type=low_confidence_scan')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['notification_type'], 'low_confidence_scan')

    def test_05_mark_single_notification_read(self):
        """Verify PATCH /api/admin-panel/notifications/<id>/mark-read/ marks notification as read."""
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.patch(f'/api/admin-panel/notifications/{self.notif1.id}/mark-read/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['is_read'])
        self.assertIsNotNone(resp.data['read_at'])

        receipt = AdminNotificationReceipt.objects.get(notification=self.notif1, user=self.admin_user)
        self.assertTrue(receipt.is_read)
        self.assertIsNotNone(receipt.read_at)

    def test_06_mark_all_notifications_read(self):
        """Verify POST /api/admin-panel/notifications/mark-all-read/ marks all unread as read."""
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.post('/api/admin-panel/notifications/mark-all-read/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['updated_count'], 3)

        unread_count = AdminNotificationReceipt.objects.filter(user=self.admin_user, is_read=False).count()
        self.assertEqual(unread_count, 0)

    def test_07_delete_notification(self):
        """Verify DELETE /api/admin-panel/notifications/<id>/ removes notification."""
        self.client.force_authenticate(user=self.admin_user)
        resp = self.client.delete(f'/api/admin-panel/notifications/{self.notif2.id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        receipt = AdminNotificationReceipt.objects.get(notification=self.notif2, user=self.admin_user)
        self.assertIsNotNone(receipt.dismissed_at)
        self.assertTrue(AdminNotification.objects.filter(id=self.notif2.id).exists())

    def test_08_notification_state_is_private_to_each_admin(self):
        second_admin = User.objects.create_user(
            email='second-admin@example.com',
            username='secondadmin',
            password='Password123!',
            is_staff=True,
            is_active=True,
        )
        second_admin.groups.add(Group.objects.get(name='HYKX Legacy API'))
        self.client.force_authenticate(user=second_admin)
        list_response = self.client.get('/api/admin-panel/notifications/')
        self.assertEqual(list_response.data['unread_count'], 3)

        self.client.force_authenticate(user=self.admin_user)
        self.client.patch(f'/api/admin-panel/notifications/{self.notif1.id}/mark-read/')

        self.client.force_authenticate(user=second_admin)
        second_response = self.client.get('/api/admin-panel/notifications/')
        self.assertEqual(second_response.data['unread_count'], 3)

    def test_09_user_email_verification_creates_admin_notification(self):
        """Verify verifying an athlete's email automatically generates a new_user_registration notification."""
        from authentication.models import OTPCode

        new_user = User.objects.create_user(
            email='newathlete@example.com',
            username='newathlete',
            password='Password123!',
            is_active=False
        )
        otp = OTPCode.objects.create(
            user=new_user,
            code='123456',
            purpose='verify'
        )

        # Clear existing notifications
        AdminNotification.objects.all().delete()

        resp = self.client.post('/api/auth/verify-email/', {
            'email': new_user.email,
            'code': '123456'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        notif = AdminNotification.objects.filter(notification_type='new_user_registration').first()
        self.assertIsNotNone(notif)
        self.assertIn('newathlete', notif.message)
        self.assertEqual(notif.metadata.get('email'), 'newathlete@example.com')


class AdminDashboardCompletionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            email='owner@example.com',
            username='owner',
            password='Password123!',
        )
        self.member = User.objects.create_user(
            email='member@example.com',
            username='member',
            password='Password123!',
            is_active=True,
            is_verified=True,
        )

    def test_member_can_create_support_ticket_and_admin_is_notified(self):
        self.client.force_authenticate(user=self.member)
        response = self.client.post('/api/support/', {
            'subject': 'Cannot finish a workout',
            'message': 'The completion button is unavailable.',
            'priority': 'high',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        ticket = SupportTicket.objects.get(pk=response.data['id'])
        self.assertEqual(ticket.member, self.member)
        self.assertEqual(ticket.message, 'The completion button is unavailable.')
        notification = AdminNotification.objects.get(notification_type='support_ticket_created')
        self.assertTrue(
            AdminNotificationReceipt.objects.filter(
                notification=notification,
                user=self.superuser,
            ).exists()
        )

    def test_superadmin_can_create_admin_and_last_superadmin_is_protected(self):
        self.client.force_authenticate(user=self.superuser)
        response = self.client.post('/api/admin-panel/team/', {
            'email': 'newadmin@example.com',
            'username': 'newadmin',
            'password': 'Password123!',
            'role': 'superadmin',
            'is_active': True,
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        profile = AdminTeamMember.objects.select_related('user').get(pk=response.data['id'])
        self.assertTrue(profile.user.is_staff)
        self.assertTrue(profile.user.is_verified)

        demote_response = self.client.patch(
            f'/api/admin-panel/team/{profile.id}/',
            {'role': 'admin'},
            format='json',
        )
        self.assertEqual(demote_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_price_change_clears_stripe_price_and_assigned_plan_cannot_be_deleted(self):
        plan = Subscription.objects.create(
            title='Pro',
            monthly_price='9.99',
            yearly_price='99.99',
            stripe_monthly_price_id='price_old_monthly',
            stripe_yearly_price_id='price_old_yearly',
        )
        UserSubscription.objects.create(user=self.member, plan=plan, status='active')
        self.client.force_authenticate(user=self.superuser)

        response = self.client.put(
            f'/api/admin-panel/subscriptions/{plan.id}/',
            {'monthly_price': '12.99'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        plan.refresh_from_db()
        self.assertEqual(plan.stripe_monthly_price_id, '')
        self.assertEqual(plan.stripe_yearly_price_id, 'price_old_yearly')

        delete_response = self.client.delete(f'/api/admin-panel/subscriptions/{plan.id}/')
        self.assertEqual(delete_response.status_code, status.HTTP_409_CONFLICT)

