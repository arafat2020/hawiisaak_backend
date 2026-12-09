import logging
from datetime import datetime, timezone as dt_timezone, timedelta
from django.conf import settings
from django.utils import timezone
import stripe

logger = logging.getLogger(__name__)


def get_stripe_secret_key():
    return getattr(settings, 'STRIPE_SECRET_KEY', '') or ''


class StripeService:
    @staticmethod
    def get_or_create_customer(user):
        """Find or create a Stripe Customer for the given user."""
        stripe.api_key = get_stripe_secret_key()
        sub = getattr(user, 'subscription', None)
        if sub and sub.stripe_customer_id:
            try:
                customer = stripe.Customer.retrieve(sub.stripe_customer_id)
                if customer and not getattr(customer, 'deleted', False):
                    return customer.id
            except Exception as e:
                logger.warning(f"Failed to retrieve Stripe customer {sub.stripe_customer_id}: {e}")

        # Search existing customer by email
        try:
            customers = stripe.Customer.list(email=user.email, limit=1)
            if customers.data:
                customer_id = customers.data[0].id
                if sub and not sub.stripe_customer_id:
                    sub.stripe_customer_id = customer_id
                    sub.save(update_fields=['stripe_customer_id'])
                return customer_id
        except Exception as e:
            logger.warning(f"Error searching Stripe customer: {e}")

        # Create new customer
        customer = stripe.Customer.create(
            email=user.email,
            name=user.username,
            metadata={'user_id': str(user.id)}
        )
        if sub:
            sub.stripe_customer_id = customer.id
            sub.save(update_fields=['stripe_customer_id'])
        return customer.id

    @staticmethod
    def get_or_create_price(plan, billing_cycle='monthly'):
        """Get or create recurring price for the plan."""
        stripe.api_key = get_stripe_secret_key()

        if billing_cycle == 'yearly' and plan.stripe_yearly_price_id:
            return plan.stripe_yearly_price_id
        elif billing_cycle == 'monthly' and plan.stripe_monthly_price_id:
            return plan.stripe_monthly_price_id

        if billing_cycle == 'yearly':
            amount = int(float(plan.yearly_price) * 100)
            interval = 'year'
        else:
            amount = int(float(plan.monthly_price) * 100)
            interval = 'month'

        if amount <= 0:
            amount = 999  # Fallback to $9.99 if price is 0

        product_id = plan.stripe_product_id
        if not product_id:
            product = stripe.Product.create(
                name=plan.title,
                description=plan.subtitle or f"{plan.title} Subscription",
                metadata={'plan_id': str(plan.id)}
            )
            product_id = product.id
            plan.stripe_product_id = product_id
            plan.save(update_fields=['stripe_product_id'])

        price = stripe.Price.create(
            unit_amount=amount,
            currency='usd',
            recurring={'interval': interval},
            product=product_id,
            metadata={'plan_id': str(plan.id), 'billing_cycle': billing_cycle}
        )

        if billing_cycle == 'yearly':
            plan.stripe_yearly_price_id = price.id
            plan.save(update_fields=['stripe_yearly_price_id'])
        else:
            plan.stripe_monthly_price_id = price.id
            plan.save(update_fields=['stripe_monthly_price_id'])

        return price.id

    @staticmethod
    def create_checkout_session(user, plan, billing_cycle='monthly', success_url=None, cancel_url=None):
        """Create a Stripe Checkout Session."""
        stripe.api_key = get_stripe_secret_key()
        customer_id = StripeService.get_or_create_customer(user)
        price_id = StripeService.get_or_create_price(plan, billing_cycle)

        success_url = success_url or 'https://hawiisaac.com/subscription/success?session_id={CHECKOUT_SESSION_ID}'
        cancel_url = cancel_url or 'https://hawiisaac.com/subscription/cancel'

        session = stripe.checkout.Session.create(
            customer=customer_id,
            mode='subscription',
            payment_method_types=['card'],
            line_items=[{
                'price': price_id,
                'quantity': 1,
            }],
            client_reference_id=str(user.id),
            metadata={
                'user_id': str(user.id),
                'plan_id': str(plan.id),
                'billing_cycle': billing_cycle,
            },
            subscription_data={
                'metadata': {
                    'user_id': str(user.id),
                    'plan_id': str(plan.id),
                    'billing_cycle': billing_cycle,
                }
            },
            success_url=success_url,
            cancel_url=cancel_url,
        )

        return session

    @staticmethod
    def create_payment_sheet(user, plan, billing_cycle='monthly'):
        """Create Ephemeral Key & Setup/Payment Intent for Mobile Payment Sheet."""
        stripe.api_key = get_stripe_secret_key()
        customer_id = StripeService.get_or_create_customer(user)

        ephemeral_key = stripe.EphemeralKey.create(
            customer=customer_id,
            stripe_version='2024-06-20'
        )

        amount = int(float(plan.yearly_price if billing_cycle == 'yearly' else plan.monthly_price) * 100)
        if amount <= 0:
            amount = 999

        payment_intent = stripe.PaymentIntent.create(
            amount=amount,
            currency='usd',
            customer=customer_id,
            automatic_payment_methods={'enabled': True},
            metadata={
                'user_id': str(user.id),
                'plan_id': str(plan.id),
                'billing_cycle': billing_cycle,
            }
        )

        return {
            'paymentIntent': payment_intent.client_secret,
            'ephemeralKey': ephemeral_key.secret,
            'customer': customer_id,
            'publishableKey': getattr(settings, 'STRIPE_PUBLISHABLE_KEY', ''),
        }

    @staticmethod
    def subscribe_with_payment_method(user, plan, billing_cycle='yearly', payment_method_id=None, save_card=True):
        """
        Custom In-App Card Subscription Flow (Screen 5 - Add Card).
        Attaches the PaymentMethod created on the mobile device directly to the customer,
        sets it as default, and creates a recurring Stripe subscription.
        """
        from .models import UserSubscription
        stripe.api_key = get_stripe_secret_key()
        customer_id = StripeService.get_or_create_customer(user)
        price_id = StripeService.get_or_create_price(plan, billing_cycle)

        # 1. Attach payment method to customer if provided
        if payment_method_id:
            try:
                stripe.PaymentMethod.attach(
                    payment_method_id,
                    customer=customer_id
                )
            except Exception as e:
                logger.warning(f"PaymentMethod attach notice: {e}")

            if save_card:
                try:
                    stripe.Customer.modify(
                        customer_id,
                        invoice_settings={'default_payment_method': payment_method_id}
                    )
                except Exception as e:
                    logger.warning(f"Failed setting default payment method on customer: {e}")

        # 2. Create the Stripe recurring subscription
        sub_kwargs = {
            'customer': customer_id,
            'items': [{'price': price_id}],
            'expand': ['latest_invoice.payment_intent'],
            'metadata': {
                'user_id': str(user.id),
                'plan_id': str(plan.id),
                'billing_cycle': billing_cycle,
            }
        }
        if payment_method_id:
            sub_kwargs['default_payment_method'] = payment_method_id

        stripe_sub = stripe.Subscription.create(**sub_kwargs)

        # 3. Check if 3D Secure / SCA action required
        latest_invoice = getattr(stripe_sub, 'latest_invoice', None)
        payment_intent = getattr(latest_invoice, 'payment_intent', None) if latest_invoice else None

        requires_action = False
        client_secret = None
        if payment_intent and getattr(payment_intent, 'status', None) == 'requires_action':
            requires_action = True
            client_secret = getattr(payment_intent, 'client_secret', None)

        # 4. Activate or update UserSubscription in local DB
        period_days = 365 if billing_cycle == 'yearly' else 30
        current_period_end = timezone.now() + timedelta(days=period_days)
        stripe_end_ts = getattr(stripe_sub, 'current_period_end', None)
        if stripe_end_ts:
            current_period_end = datetime.fromtimestamp(stripe_end_ts, tz=dt_timezone.utc)

        user_sub, _ = UserSubscription.objects.update_or_create(
            user=user,
            defaults={
                'plan': plan,
                'status': 'active' if not requires_action else 'incomplete',
                'billing_cycle': billing_cycle,
                'payment_source': 'stripe',
                'stripe_customer_id': customer_id,
                'stripe_subscription_id': stripe_sub.id,
                'started_at': timezone.now(),
                'current_period_end': current_period_end,
                'cancel_at_period_end': False,
            }
        )

        return {
            'success': True,
            'status': user_sub.status,
            'requires_action': requires_action,
            'client_secret': client_secret,
            'stripe_subscription_id': stripe_sub.id,
            'user_subscription': user_sub,
        }

    @staticmethod
    def cancel_subscription(user):
        """Cancel subscription at period end."""
        stripe.api_key = get_stripe_secret_key()
        sub = getattr(user, 'subscription', None)
        if not sub:
            return None, "No active subscription found."

        if sub.stripe_subscription_id:
            try:
                stripe.Subscription.modify(
                    sub.stripe_subscription_id,
                    cancel_at_period_end=True
                )
            except Exception as e:
                logger.warning(f"Failed to cancel Stripe subscription: {e}")

        sub.cancel_at_period_end = True
        sub.canceled_at = timezone.now()
        sub.save(update_fields=['cancel_at_period_end', 'canceled_at'])
        return sub, None
