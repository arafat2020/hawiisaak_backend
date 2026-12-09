import json
import logging
from datetime import datetime, timezone as dt_timezone, timedelta
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema, OpenApiResponse
import stripe

from .models import Subscription, UserSubscription
from .serializers import (
    SubscriptionSerializer, UserSubscriptionSerializer,
    CreateCheckoutSessionSerializer, DirectSubscribeSerializer,
    VerifyGooglePlayPurchaseSerializer, VerifyAppleAppStorePurchaseSerializer,
    RestorePurchasesSerializer, InAppPurchaseTransactionSerializer,
)
from .google_play_service import GooglePlayService
from .apple_iap_service import AppleIAPService
from .stripe_service import StripeService, get_stripe_secret_key
from .services import create_admin_notification, create_user_notification

logger = logging.getLogger(__name__)
User = get_user_model()


class SubscriptionPlanListView(APIView):
    """
    GET /api/subscriptions/plans/
    Public / authenticated endpoint to view available active subscription packages.
    """
    permission_classes = [AllowAny]

    @extend_schema(responses={200: SubscriptionSerializer(many=True)})
    def get(self, request):
        plans = Subscription.objects.filter(is_active=True).order_by('monthly_price')
        return Response(SubscriptionSerializer(plans, many=True).data, status=status.HTTP_200_OK)


class UserSubscriptionStatusView(APIView):
    """
    GET /api/subscriptions/status/ and GET /api/subscriptions/my-subscription/
    Returns the authenticated user's verified premium entitlement status, current tier, and renewal info.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSubscriptionSerializer})
    def get(self, request):
        user = request.user
        sub = getattr(user, 'subscription', None)
        is_premium = user.is_premium
        entitlements = [
            "bespoke_workout_plans",
            "ai_equipment_scanner",
            "advanced_progress_analytics",
            "unlimited_workout_sessions",
            "custom_workout_routines",
            "priority_support",
        ] if is_premium else [
            "free_workouts",
            "basic_catalog",
        ]

        if not sub or not sub.is_valid:
            return Response({
                'is_premium': False,
                'has_subscription': bool(sub),
                'status': sub.status if sub else 'none',
                'is_valid': False,
                'message': 'No active subscription found.',
                'entitlements': entitlements,
                'subscription': UserSubscriptionSerializer(sub).data if sub else None,
            }, status=status.HTTP_200_OK)

        return Response({
            'is_premium': True,
            'has_subscription': True,
            'status': sub.status,
            'is_valid': True,
            'message': 'Active subscription found.',
            'entitlements': entitlements,
            'subscription': UserSubscriptionSerializer(sub).data,
        }, status=status.HTTP_200_OK)


class CreateCheckoutSessionView(APIView):
    """
    POST /api/subscriptions/checkout/
    Initiate Stripe checkout session or mobile payment sheet for a chosen subscription plan.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=CreateCheckoutSessionSerializer,
        responses={
            200: OpenApiResponse(description='Checkout session or payment sheet initiated successfully.'),
            400: OpenApiResponse(description='Invalid plan or parameters.'),
        }
    )
    def post(self, request):
        serializer = CreateCheckoutSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        plan_id = serializer.validated_data['plan_id']
        billing_cycle = serializer.validated_data['billing_cycle']
        success_url = serializer.validated_data.get('success_url')
        cancel_url = serializer.validated_data.get('cancel_url')
        is_payment_sheet = serializer.validated_data.get('payment_sheet', False)

        try:
            plan = Subscription.objects.get(pk=plan_id, is_active=True)
        except Subscription.DoesNotExist:
            return Response({'detail': 'Subscription plan not found or inactive.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            if is_payment_sheet:
                data = StripeService.create_payment_sheet(request.user, plan, billing_cycle)
                return Response(data, status=status.HTTP_200_OK)
            else:
                session = StripeService.create_checkout_session(
                    user=request.user,
                    plan=plan,
                    billing_cycle=billing_cycle,
                    success_url=success_url,
                    cancel_url=cancel_url,
                )
                return Response({
                    'checkout_url': session.url,
                    'session_id': session.id,
                    'publishable_key': getattr(settings, 'STRIPE_PUBLISHABLE_KEY', ''),
                }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.exception(f"Stripe error creating checkout: {e}")
            return Response({'detail': f'Stripe payment initiation error: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)


class DirectSubscribeView(APIView):
    """
    POST /api/subscriptions/subscribe/
    Native in-app subscription with credit/debit card (Figma Screen 5: Add Card).
    Receives payment_method_id created on device and activates subscription.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=DirectSubscribeSerializer,
        responses={
            200: OpenApiResponse(description='Subscription activated or 3DS authentication required.'),
            400: OpenApiResponse(description='Payment failed or invalid parameters.'),
        }
    )
    def post(self, request):
        serializer = DirectSubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        plan_id = serializer.validated_data['plan_id']
        billing_cycle = serializer.validated_data['billing_cycle']
        payment_method_id = serializer.validated_data['payment_method_id']
        save_card = serializer.validated_data.get('save_card', True)

        try:
            plan = Subscription.objects.get(pk=plan_id, is_active=True)
        except Subscription.DoesNotExist:
            return Response({'detail': 'Subscription plan not found or inactive.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            result = StripeService.subscribe_with_payment_method(
                user=request.user,
                plan=plan,
                billing_cycle=billing_cycle,
                payment_method_id=payment_method_id,
                save_card=save_card,
            )
            user_sub = result['user_subscription']
            if not result['requires_action']:
                create_admin_notification(
                    notification_type='new_subscription',
                    title='New Subscription Activated',
                    message=f'{request.user.email} subscribed to {plan.title} ({billing_cycle}).',
                    link='/dashboard/subscription',
                    metadata={'user_id': request.user.id, 'plan_id': plan.id, 'billing_cycle': billing_cycle},
                    dedupe_key=f'subscription:{user_sub.stripe_subscription_id or user_sub.id}',
                )
            create_user_notification(
                user=request.user,
                title='Subscription Activated',
                message=f'Your {plan.title} ({billing_cycle}) membership is now active. Enjoy full access to all features.',
                notification_type='system',
                link='/subscriptions/my-subscription/'
            )

            return Response({
                'success': True,
                'status': result['status'],
                'requires_action': result['requires_action'],
                'client_secret': result['client_secret'],
                'message': 'Subscription activated successfully!' if not result['requires_action'] else 'Card authentication required.',
                'subscription': UserSubscriptionSerializer(user_sub).data,
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.exception(f"Error subscribing with card: {e}")
            return Response({'detail': f'Card payment error: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)


class CancelSubscriptionView(APIView):
    """
    POST /api/subscriptions/cancel/
    Cancel the authenticated user's active subscription at period end.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        sub, err = StripeService.cancel_subscription(request.user)
        if err:
            return Response({'detail': err}, status=status.HTTP_400_BAD_REQUEST)

        create_admin_notification(
            notification_type='subscription_cancelled',
            title='Subscription Cancelled',
            message=f'{request.user.email} cancelled their subscription.',
            link='/dashboard/subscription',
            metadata={'user_id': request.user.id},
            dedupe_key=f'subscription-cancelled:{sub.stripe_subscription_id or sub.id}',
        )

        return Response({
            'detail': 'Subscription scheduled to cancel at end of billing period.',
            'status': sub.status,
            'cancel_at_period_end': sub.cancel_at_period_end,
            'current_period_end': sub.current_period_end,
        }, status=status.HTTP_200_OK)


class GooglePlayVerifyView(APIView):
    """
    POST /api/subscriptions/google-play/verify/
    Google Play Billing (Android In-App Purchase) verification, acknowledgement, and activation.
    Validates token against Google Play Developer API, checks cross-account reuse, and grants entitlement.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=VerifyGooglePlayPurchaseSerializer,
        responses={
            200: OpenApiResponse(description='Google Play In-App Purchase verified and subscription activated.'),
            400: OpenApiResponse(description='Invalid purchase payload or plan.'),
        }
    )
    def post(self, request):
        serializer = VerifyGooglePlayPurchaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product_id = serializer.validated_data['product_id']
        purchase_token = serializer.validated_data['purchase_token']
        order_id = serializer.validated_data.get('order_id', '')
        package_name = serializer.validated_data.get('package_name')
        plan_id = serializer.validated_data.get('plan_id')

        service = GooglePlayService()
        try:
            user_sub, txn = service.verify_and_acknowledge_subscription(
                user=request.user,
                product_id=product_id,
                purchase_token=purchase_token,
                package_name=package_name,
                order_id=order_id,
                plan_id=plan_id
            )
        except Exception as e:
            logger.warning(f"Google Play verification error for user {request.user.email}: {e}")
            detail = getattr(e, 'detail', str(e))
            if isinstance(detail, list) and len(detail) == 1:
                detail = detail[0]
            return Response({'detail': detail}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'success': True,
            'is_premium': True,
            'status': user_sub.status,
            'payment_source': 'google_play',
            'message': 'Google Play subscription verified and activated successfully!',
            'subscription': UserSubscriptionSerializer(user_sub).data,
            'transaction': InAppPurchaseTransactionSerializer(txn).data if txn else None,
        }, status=status.HTTP_200_OK)


class AppleAppStoreVerifyView(APIView):
    """
    POST /api/subscriptions/apple/verify/
    Apple App Store (StoreKit / iOS In-App Purchase) verification and activation.
    Validates signed transaction info / App Store Server API, checks cross-account reuse, and grants entitlement.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=VerifyAppleAppStorePurchaseSerializer,
        responses={
            200: OpenApiResponse(description='Apple App Store In-App Purchase verified and subscription activated.'),
            400: OpenApiResponse(description='Invalid purchase payload or plan.'),
        }
    )
    def post(self, request):
        serializer = VerifyAppleAppStorePurchaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product_id = serializer.validated_data['product_id']
        original_txn_id = serializer.validated_data.get('original_transaction_id') or serializer.validated_data.get('transaction_id', '')
        transaction_id = serializer.validated_data.get('transaction_id', '')
        signed_transaction_info = serializer.validated_data.get('signed_transaction_info', '')
        plan_id = serializer.validated_data.get('plan_id')

        service = AppleIAPService()
        try:
            user_sub, txn = service.verify_apple_purchase(
                user=request.user,
                product_id=product_id,
                transaction_id=transaction_id,
                original_transaction_id=original_txn_id,
                signed_transaction_info=signed_transaction_info,
                plan_id=plan_id
            )
        except Exception as e:
            logger.warning(f"Apple IAP verification error for user {request.user.email}: {e}")
            detail = getattr(e, 'detail', str(e))
            if isinstance(detail, list) and len(detail) == 1:
                detail = detail[0]
            return Response({'detail': detail}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'success': True,
            'is_premium': True,
            'status': user_sub.status,
            'payment_source': 'apple_app_store',
            'message': 'Apple App Store subscription verified and activated successfully!',
            'subscription': UserSubscriptionSerializer(user_sub).data,
            'transaction': InAppPurchaseTransactionSerializer(txn).data if txn else None,
        }, status=status.HTTP_200_OK)


class RestorePurchasesView(APIView):
    """
    POST /api/subscriptions/restore/
    Restores previously completed store purchases for the authenticated user across Android and iOS.
    Iterates over client-provided purchase receipts/tokens, checks cross-account ownership,
    and restores valid active subscriptions.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=RestorePurchasesSerializer,
        responses={
            200: OpenApiResponse(description='Purchases reconciled and restored successfully.'),
            400: OpenApiResponse(description='Invalid request data.'),
        }
    )
    def post(self, request):
        serializer = RestorePurchasesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        purchases = serializer.validated_data['purchases']
        restored_count = 0
        errors = []
        last_activated_sub = None

        google_service = GooglePlayService()
        apple_service = AppleIAPService()

        for item in purchases:
            store = item.get('store')
            product_id = item.get('product_id')

            try:
                if store == 'google_play':
                    token = item.get('purchase_token')
                    if not token:
                        continue
                    user_sub, _ = google_service.verify_and_acknowledge_subscription(
                        user=request.user,
                        product_id=product_id,
                        purchase_token=token,
                        order_id=item.get('transaction_id', '')
                    )
                    restored_count += 1
                    last_activated_sub = user_sub
                elif store == 'apple_app_store':
                    orig_txn = item.get('original_transaction_id') or item.get('transaction_id', '')
                    signed_info = item.get('signed_transaction_info', '')
                    if not orig_txn and not signed_info:
                        continue
                    user_sub, _ = apple_service.verify_apple_purchase(
                        user=request.user,
                        product_id=product_id,
                        transaction_id=item.get('transaction_id', ''),
                        original_transaction_id=orig_txn,
                        signed_transaction_info=signed_info
                    )
                    restored_count += 1
                    last_activated_sub = user_sub
            except Exception as e:
                err_msg = str(getattr(e, 'detail', e))
                errors.append(f"{store} ({product_id}): {err_msg}")

        active_sub = getattr(request.user, 'subscription', None)
        is_premium = request.user.is_premium

        return Response({
            'success': True,
            'is_premium': is_premium,
            'restored_count': restored_count,
            'errors': errors if errors else None,
            'message': f'Restored {restored_count} active subscription(s).' if restored_count > 0 else 'No active subscriptions found to restore.',
            'subscription': UserSubscriptionSerializer(active_sub).data if active_sub else None,
        }, status=status.HTTP_200_OK)


class GooglePlayPubSubWebhookView(APIView):
    """
    POST /api/subscriptions/google-play/webhook/
    Webhook receiver for Google Cloud Pub/Sub Real-time Developer Notifications (RTDN).
    Handles automatic renewals, cancellations, expiries, and revocations asynchronously.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        service = GooglePlayService()
        success, message = service.process_pubsub_rtdn(request.data)
        if not success:
            logger.warning(f"Google Play RTDN processing warning: {message}")
        return Response({'success': True, 'message': message}, status=status.HTTP_200_OK)


class AppleServerNotificationV2WebhookView(APIView):
    """
    POST /api/subscriptions/apple/webhook/
    Webhook receiver for Apple App Store Server Notifications V2.
    Decodes signedPayload (JWS), validates lifecycle event, and updates user entitlements.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        service = AppleIAPService()
        success, message = service.process_app_store_server_notification_v2(request.data)
        if not success:
            logger.warning(f"Apple Server Notification V2 warning: {message}")
        return Response({'success': True, 'message': message}, status=status.HTTP_200_OK)


class StripeWebhookView(APIView):
    """
    POST /api/subscriptions/webhook/
    Webhook receiver for Stripe billing and checkout events.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        payload = request.body
        sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
        webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', '')

        event = None
        if webhook_secret and sig_header:
            try:
                event = stripe.Webhook.construct_event(
                    payload, sig_header, webhook_secret
                )
            except ValueError:
                return Response({'detail': 'Invalid payload.'}, status=status.HTTP_400_BAD_REQUEST)
            except stripe.SignatureVerificationError:
                return Response({'detail': 'Invalid signature.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            try:
                event = json.loads(payload.decode('utf-8'))
            except Exception as e:
                return Response({'detail': f'Payload decode error: {e}'}, status=status.HTTP_400_BAD_REQUEST)

        event_type = event.get('type')
        data_object = event.get('data', {}).get('object', {})

        logger.info(f"Received Stripe webhook event: {event_type}")

        # 1. Checkout session completed
        if event_type == 'checkout.session.completed':
            client_ref = data_object.get('client_reference_id')
            metadata = data_object.get('metadata', {})
            user_id = client_ref or metadata.get('user_id')
            plan_id = metadata.get('plan_id')
            billing_cycle = metadata.get('billing_cycle', 'monthly')
            customer_id = data_object.get('customer')
            subscription_id = data_object.get('subscription')
            session_id = data_object.get('id')

            user = None
            if user_id:
                user = User.objects.filter(pk=user_id).first()

            if not user and customer_id:
                user_sub = UserSubscription.objects.filter(stripe_customer_id=customer_id).first()
                if user_sub:
                    user = user_sub.user

            if user:
                plan = Subscription.objects.filter(pk=plan_id).first() if plan_id else None
                period_days = 365 if billing_cycle == 'yearly' else 30
                current_period_end = timezone.now() + timedelta(days=period_days)

                user_sub, _ = UserSubscription.objects.update_or_create(
                    user=user,
                    defaults={
                        'plan': plan,
                        'status': 'active',
                        'billing_cycle': billing_cycle,
                        'payment_source': 'stripe',
                        'stripe_customer_id': customer_id or '',
                        'stripe_subscription_id': subscription_id or '',
                        'stripe_session_id': session_id or '',
                        'started_at': timezone.now(),
                        'current_period_end': current_period_end,
                        'cancel_at_period_end': False,
                    }
                )
                create_admin_notification(
                    notification_type='new_subscription',
                    title='New Subscription Activated',
                    message=f'{user.email} subscribed to {plan.title if plan else "a plan"} ({billing_cycle}).',
                    link='/dashboard/subscription',
                    metadata={'user_id': user.id, 'plan_id': plan.id if plan else None, 'billing_cycle': billing_cycle},
                    dedupe_key=f'subscription:{subscription_id or session_id or event.get("id")}',
                )
                logger.info(f"Activated subscription for user {user.email}")
                try:
                    from dashboard.services import create_user_notification
                    plan_name = plan.title if plan else 'Pro'
                    create_user_notification(
                        user=user,
                        title='Subscription Activated',
                        message=f'Your {plan_name} ({billing_cycle}) membership is now active. Enjoy full access to all features.',
                        notification_type='system',
                        link='/subscriptions/my-subscription/'
                    )
                except Exception:
                    pass

        # 2. Payment intent succeeded (mobile payment sheet / custom flow)
        elif event_type == 'payment_intent.succeeded':
            metadata = data_object.get('metadata', {})
            user_id = metadata.get('user_id')
            plan_id = metadata.get('plan_id')
            billing_cycle = metadata.get('billing_cycle', 'monthly')
            customer_id = data_object.get('customer')

            user = None
            if user_id:
                user = User.objects.filter(pk=user_id).first()
            if not user and customer_id:
                user_sub = UserSubscription.objects.filter(stripe_customer_id=customer_id).first()
                if user_sub:
                    user = user_sub.user

            if user:
                plan = Subscription.objects.filter(pk=plan_id).first() if plan_id else None
                period_days = 365 if billing_cycle == 'yearly' else 30
                current_period_end = timezone.now() + timedelta(days=period_days)
                user_sub, _ = UserSubscription.objects.update_or_create(
                    user=user,
                    defaults={
                        'plan': plan,
                        'status': 'active',
                        'billing_cycle': billing_cycle,
                        'payment_source': 'stripe',
                        'stripe_customer_id': customer_id or '',
                        'started_at': timezone.now(),
                        'current_period_end': current_period_end,
                        'cancel_at_period_end': False,
                    }
                )
                create_admin_notification(
                    notification_type='new_subscription',
                    title='New Subscription Activated',
                    message=f'{user.email} subscribed to {plan.title if plan else "a plan"} ({billing_cycle}).',
                    link='/dashboard/subscription',
                    metadata={'user_id': user.id, 'plan_id': plan.id if plan else None, 'billing_cycle': billing_cycle},
                    dedupe_key=f'subscription:{user_sub.stripe_subscription_id or data_object.get("id") or user_sub.id}',
                )
                logger.info(f"Activated subscription via payment_intent for user {user.email}")

        # 3. Invoice payment succeeded (renewals)
        elif event_type == 'invoice.payment_succeeded':
            customer_id = data_object.get('customer')
            subscription_id = data_object.get('subscription')
            user_sub = UserSubscription.objects.filter(stripe_customer_id=customer_id).first()
            if not user_sub and subscription_id:
                user_sub = UserSubscription.objects.filter(stripe_subscription_id=subscription_id).first()

            if user_sub:
                user_sub.status = 'active'
                lines = data_object.get('lines', {}).get('data', [])
                if lines and 'period' in lines[0] and 'end' in lines[0]['period']:
                    ts = lines[0]['period']['end']
                    user_sub.current_period_end = datetime.fromtimestamp(ts, tz=dt_timezone.utc)
                else:
                    days = 365 if user_sub.billing_cycle == 'yearly' else 30
                    user_sub.current_period_end = timezone.now() + timedelta(days=days)
                user_sub.save(update_fields=['status', 'current_period_end'])

        # 3. Customer subscription updated
        elif event_type == 'customer.subscription.updated':
            subscription_id = data_object.get('id')
            user_sub = UserSubscription.objects.filter(stripe_subscription_id=subscription_id).first()
            if user_sub:
                stripe_status = data_object.get('status', 'active')
                user_sub.status = stripe_status if stripe_status in ['active', 'trialing', 'past_due', 'canceled'] else 'active'
                user_sub.cancel_at_period_end = data_object.get('cancel_at_period_end', False)
                current_period_end_ts = data_object.get('current_period_end')
                if current_period_end_ts:
                    user_sub.current_period_end = datetime.fromtimestamp(current_period_end_ts, tz=dt_timezone.utc)
                user_sub.save(update_fields=['status', 'cancel_at_period_end', 'current_period_end'])

        # 4. Customer subscription deleted / expired
        elif event_type == 'customer.subscription.deleted':
            subscription_id = data_object.get('id')
            user_sub = UserSubscription.objects.filter(stripe_subscription_id=subscription_id).first()
            if user_sub:
                user_sub.status = 'canceled'
                user_sub.canceled_at = timezone.now()
                user_sub.save(update_fields=['status', 'canceled_at'])
                create_admin_notification(
                    notification_type='subscription_cancelled',
                    title='Subscription Cancelled',
                    message=f'{user_sub.user.email} subscription was cancelled.',
                    link='/dashboard/subscription',
                    metadata={'user_id': user_sub.user_id},
                    dedupe_key=f'subscription-cancelled:{subscription_id or user_sub.id}',
                )

        return Response({'status': 'success', 'event': event_type}, status=status.HTTP_200_OK)
