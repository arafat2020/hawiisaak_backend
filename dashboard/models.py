from django.db import models
from django.conf import settings
from django.utils import timezone
from cloudinary.models import CloudinaryField


class ScanLog(models.Model):
    RESULT_CHOICES = [
        ('matched', 'Matched'),
        ('low_confidence', 'Low Confidence'),
        ('failed', 'Failed'),
        ('fallback_match', 'Fallback Match'),
        ('manually_selected', 'Manually Selected'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='scan_logs')
    image = CloudinaryField('image', folder='scans/', null=True, blank=True)
    equipment = models.ForeignKey('workout.Equipment', on_delete=models.SET_NULL, null=True, blank=True, related_name='scan_logs')
    selected_equipment = models.ForeignKey('workout.Equipment', on_delete=models.SET_NULL, null=True, blank=True, related_name='manual_scan_logs')
    equipment_matched = models.CharField(max_length=200, blank=True)
    detected_name = models.CharField(max_length=200, blank=True)
    mode = models.CharField(max_length=20, default='auto')
    confidence = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    location = models.CharField(max_length=200, blank=True)
    result = models.CharField(max_length=25, choices=RESULT_CHOICES, default='failed')
    scanned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-scanned_at']

    def __str__(self):
        return f"{self.user} - {self.equipment_matched} - {self.result}"


class SupportTicket(models.Model):
    PRIORITY_CHOICES = [('high', 'High'), ('medium', 'Medium'), ('low', 'Low')]
    STATUS_CHOICES = [('open', 'Open'), ('pending', 'Pending'), ('resolved', 'Resolved')]

    ticket_number = models.CharField(max_length=20, unique=True)
    subject = models.CharField(max_length=300)
    message = models.TextField(blank=True)
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.ticket_number} - {self.subject}"


class Subscription(models.Model):
    title = models.CharField(max_length=100)
    tier_badge = models.CharField(max_length=50, blank=True)
    cta_label = models.CharField(max_length=100, blank=True)
    subtitle = models.TextField(blank=True)
    benefits = models.JSONField(default=list)

    monthly_price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    monthly_billing_note = models.CharField(max_length=200, blank=True)
    monthly_save_badge = models.CharField(max_length=50, blank=True)

    yearly_price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    yearly_cadence_label = models.CharField(max_length=100, blank=True)
    yearly_billing_note = models.CharField(max_length=200, blank=True)
    yearly_save_badge = models.CharField(max_length=50, blank=True)

    stripe_product_id = models.CharField(max_length=100, blank=True, default='')
    stripe_monthly_price_id = models.CharField(max_length=100, blank=True, default='')
    stripe_yearly_price_id = models.CharField(max_length=100, blank=True, default='')

    # Google Play / In-App Purchase Product IDs
    google_monthly_product_id = models.CharField(max_length=100, blank=True, default='hykx_pro_monthly')
    google_yearly_product_id = models.CharField(max_length=100, blank=True, default='hykx_pro_yearly')

    # Apple App Store In-App Purchase Product IDs
    apple_monthly_product_id = models.CharField(max_length=100, blank=True, default='hykx_pro_monthly')
    apple_yearly_product_id = models.CharField(max_length=100, blank=True, default='hykx_pro_yearly')

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class UserSubscription(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('trialing', 'Trialing'),
        ('past_due', 'Past Due'),
        ('canceled', 'Canceled'),
        ('incomplete', 'Incomplete'),
        ('expired', 'Expired'),
    ]
    BILLING_CYCLE_CHOICES = [
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
    ]
    PAYMENT_SOURCE_CHOICES = [
        ('stripe', 'Stripe'),
        ('google_play', 'Google Play (Android IAP)'),
        ('apple_app_store', 'Apple App Store (iOS IAP)'),
        ('manual', 'Manual / Admin'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='subscription')
    plan = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='user_subscriptions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    billing_cycle = models.CharField(max_length=10, choices=BILLING_CYCLE_CHOICES, default='monthly')
    payment_source = models.CharField(max_length=30, choices=PAYMENT_SOURCE_CHOICES, default='stripe')

    # Stripe tracking
    stripe_customer_id = models.CharField(max_length=100, blank=True, default='')
    stripe_subscription_id = models.CharField(max_length=100, blank=True, default='')
    stripe_session_id = models.CharField(max_length=100, blank=True, default='')

    # Google Play In-App Purchase tracking
    google_purchase_token = models.TextField(blank=True, default='')
    google_order_id = models.CharField(max_length=150, blank=True, default='')
    google_product_id = models.CharField(max_length=100, blank=True, default='')

    # Apple App Store In-App Purchase tracking
    apple_original_transaction_id = models.CharField(max_length=150, blank=True, default='')
    apple_product_id = models.CharField(max_length=100, blank=True, default='')

    # Lifecycle & Verification Metadata
    environment = models.CharField(max_length=20, choices=[('production', 'Production'), ('sandbox', 'Sandbox')], default='production')
    auto_renew_status = models.BooleanField(default=True)
    grace_period_expires_at = models.DateTimeField(null=True, blank=True)
    in_retry_billing = models.BooleanField(default=False)
    last_verified_at = models.DateTimeField(null=True, blank=True)

    started_at = models.DateTimeField(default=timezone.now)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        plan_name = self.plan.title if self.plan else 'Custom Plan'
        return f"{self.user.email} - {plan_name} ({self.status})"

    @property
    def is_valid(self):
        if self.status in ['active', 'trialing']:
            if self.grace_period_expires_at and self.grace_period_expires_at > timezone.now():
                return True
            if self.current_period_end:
                return self.current_period_end > timezone.now()
            return True
        return False


class InAppPurchaseTransaction(models.Model):
    STORE_CHOICES = [
        ('google_play', 'Google Play'),
        ('apple_app_store', 'Apple App Store'),
    ]
    STATUS_CHOICES = [
        ('verified', 'Verified'),
        ('failed', 'Failed'),
        ('renewed', 'Renewed'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
        ('refunded', 'Refunded'),
        ('revoked', 'Revoked'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='iap_transactions')
    store = models.CharField(max_length=30, choices=STORE_CHOICES)
    product_id = models.CharField(max_length=100)
    transaction_id = models.CharField(max_length=255, blank=True, db_index=True)
    original_transaction_id = models.CharField(max_length=255, blank=True, db_index=True)
    purchase_token = models.TextField(blank=True)
    token_hash = models.CharField(max_length=64, blank=True, db_index=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='verified')
    environment = models.CharField(max_length=20, default='production')
    purchase_date = models.DateTimeField(null=True, blank=True)
    expires_date = models.DateTimeField(null=True, blank=True)
    revocation_date = models.DateTimeField(null=True, blank=True)
    raw_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['store', 'original_transaction_id']),
            models.Index(fields=['store', 'token_hash']),
            models.Index(fields=['user', 'store']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.store} - {self.product_id} ({self.status})"



class AppSettings(models.Model):
    app_name = models.CharField(max_length=100, default='Hawiisaac')
    support_email = models.EmailField(default='support@hawiisaac.com')
    default_unit_system = models.CharField(
        max_length=10,
        choices=[('metric', 'Metric'), ('imperial', 'Imperial')],
        default='metric'
    )
    equipment_scanning_enabled = models.BooleanField(default=True)
    progress_reminders_enabled = models.BooleanField(default=True)
    maintenance_mode = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'App Settings'
        verbose_name_plural = 'App Settings'
        permissions = [('access_admin_api', 'Can access the administrative API')]

    def __str__(self):
        return self.app_name


class AdminTeamMember(models.Model):
    ROLE_CHOICES = [('superadmin', 'Super Admin'), ('admin', 'Admin'), ('support', 'Support')]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='admin_profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='admin')
    is_active = models.BooleanField(default=True)
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.role}"


class AdminNotification(models.Model):
    NOTIFICATION_TYPES = [
        ('new_user_registration', 'New User Registration'),
        ('new_subscription', 'New Subscription'),
        ('subscription_cancelled', 'Subscription Cancelled'),
        ('low_confidence_scan', 'Low Confidence AI Scan'),
        ('support_ticket_created', 'Support Ticket Created'),
        ('system_alert', 'System Alert'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='admin_notifications',
        help_text='Specific admin recipient, or null if broadcast to all admins.'
    )
    notification_type = models.CharField(max_length=40, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=300, blank=True, default='')
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.notification_type}] {self.title}"


class UserNotification(models.Model):
    NOTIFICATION_TYPES = [
        ('offer', 'Offer & Promotion'),
        ('reminder', 'Workout Reminder'),
        ('streak', 'Streak Alert'),
        ('system', 'System Announcement'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='user_notifications',
        null=True,
        blank=True,
        help_text='Specific user recipient, or null if broadcast to all users.'
    )
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES, default='offer')
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=300, blank=True, default='')
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.user.email if self.user else 'All'})"


class AdminNotificationReceipt(models.Model):
    notification = models.ForeignKey(
        AdminNotification,
        on_delete=models.CASCADE,
        related_name='receipts',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='admin_notification_receipts',
    )
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    dismissed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['notification', 'user'],
                name='unique_admin_notification_receipt',
            )
        ]
        indexes = [
            models.Index(fields=['user', 'is_read', 'dismissed_at']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.notification.title}"
