from django.urls import path
from .subscription_views import (
    SubscriptionPlanListView,
    UserSubscriptionStatusView,
    CreateCheckoutSessionView,
    DirectSubscribeView,
    CancelSubscriptionView,
    StripeWebhookView,
    GooglePlayVerifyView,
    AppleAppStoreVerifyView,
    RestorePurchasesView,
    GooglePlayPubSubWebhookView,
    AppleServerNotificationV2WebhookView,
)

urlpatterns = [
    path('plans/', SubscriptionPlanListView.as_view(), name='subscription-plans'),
    path('status/', UserSubscriptionStatusView.as_view(), name='subscription-status'),
    path('my-subscription/', UserSubscriptionStatusView.as_view(), name='user-subscription-status'),
    path('checkout/', CreateCheckoutSessionView.as_view(), name='subscription-checkout'),
    path('subscribe/', DirectSubscribeView.as_view(), name='subscription-direct-subscribe'),
    path('card-payment/', DirectSubscribeView.as_view(), name='subscription-card-payment'),
    path('google-play/verify/', GooglePlayVerifyView.as_view(), name='subscription-google-play-verify'),
    path('apple/verify/', AppleAppStoreVerifyView.as_view(), name='subscription-apple-verify'),
    path('restore/', RestorePurchasesView.as_view(), name='subscription-restore'),
    path('restore-purchases/', RestorePurchasesView.as_view(), name='subscription-restore-purchases'),
    path('cancel/', CancelSubscriptionView.as_view(), name='subscription-cancel'),
    path('webhook/', StripeWebhookView.as_view(), name='stripe-webhook'),
    path('google-play/webhook/', GooglePlayPubSubWebhookView.as_view(), name='google-play-pubsub-webhook'),
    path('apple/webhook/', AppleServerNotificationV2WebhookView.as_view(), name='apple-server-notifications-webhook'),
]
