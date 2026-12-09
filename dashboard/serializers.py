from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import (
    ScanLog, SupportTicket, Subscription, UserSubscription, InAppPurchaseTransaction,
    AppSettings, AdminTeamMember, UserNotification, AdminNotificationReceipt,
)


# ─── Dashboard ────────────────────────────────────────────────────────────────

class DayValueSerializer(serializers.Serializer):
    day = serializers.IntegerField()
    value = serializers.IntegerField()


class ScansVsWorkoutsSerializer(serializers.Serializer):
    scans = DayValueSerializer(many=True)
    workouts = DayValueSerializer(many=True)


class ScansByCategorySerializer(serializers.Serializer):
    category = serializers.CharField()
    count = serializers.IntegerField()


class RecentActivitySerializer(serializers.Serializer):
    member = serializers.CharField()
    action = serializers.CharField()
    details = serializers.CharField()
    time = serializers.DateTimeField()


class AdminDashboardSerializer(serializers.Serializer):
    total_members = serializers.IntegerField()
    equipment_scans_this_week = serializers.IntegerField()
    workouts_logged = serializers.IntegerField()
    open_support_requests = serializers.IntegerField()
    scans_by_category = ScansByCategorySerializer(many=True)
    scans_vs_workouts = ScansVsWorkoutsSerializer()
    recent_activity = RecentActivitySerializer(many=True)


# ─── Users ────────────────────────────────────────────────────────────────────

class AdminUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    member = serializers.CharField()
    email = serializers.EmailField()
    joined_date = serializers.DateTimeField()
    plan = serializers.CharField()
    last_scan_time = serializers.DateTimeField(allow_null=True)
    workouts = serializers.IntegerField()
    status = serializers.CharField()


# ─── Equipment ────────────────────────────────────────────────────────────────

class AdminEquipmentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    equipment_name = serializers.CharField()
    category = serializers.CharField(allow_null=True)
    exercises = serializers.IntegerField()
    scan_volume = serializers.IntegerField()
    match_accuracy = serializers.DecimalField(max_digits=5, decimal_places=2)


# ─── Workouts ─────────────────────────────────────────────────────────────────

class AdminWorkoutSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    workout = serializers.CharField()
    linked_equipment = serializers.ListField(child=serializers.CharField())
    duration = serializers.IntegerField()
    level = serializers.CharField()
    completions = serializers.IntegerField()
    state = serializers.CharField()


# ─── Scan Activity ────────────────────────────────────────────────────────────

class ScanVolumeSerializer(serializers.Serializer):
    scans = DayValueSerializer(many=True)


class ScanLogSerializer(serializers.ModelSerializer):
    member = serializers.SerializerMethodField()

    class Meta:
        model = ScanLog
        fields = ['id', 'member', 'equipment_matched', 'confidence', 'location', 'result', 'scanned_at']

    def get_member(self, obj):
        return obj.user.username if obj.user else 'Unknown'


# ─── Support ──────────────────────────────────────────────────────────────────

class SupportTicketSerializer(serializers.ModelSerializer):
    member = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicket
        fields = ['id', 'ticket_number', 'subject', 'message', 'member', 'priority', 'status', 'created_at', 'updated_at']
        read_only_fields = ['id', 'ticket_number', 'member', 'created_at', 'updated_at']

    def get_member(self, obj):
        return obj.member.username if obj.member else 'Unknown'


# ─── Subscription ─────────────────────────────────────────────────────────────

class SubscriptionSerializer(serializers.ModelSerializer):
    currency = serializers.SerializerMethodField()
    currency_symbol = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = '__all__'
        read_only_fields = ['id', 'created_at']

    @extend_schema_field(serializers.CharField())
    def get_currency(self, obj):
        return 'usd'

    @extend_schema_field(serializers.CharField())
    def get_currency_symbol(self, obj):
        return '$'

    def update(self, instance, validated_data):
        monthly_changed = (
            'monthly_price' in validated_data
            and validated_data['monthly_price'] != instance.monthly_price
        )
        yearly_changed = (
            'yearly_price' in validated_data
            and validated_data['yearly_price'] != instance.yearly_price
        )
        instance = super().update(instance, validated_data)
        update_fields = []
        if monthly_changed and instance.stripe_monthly_price_id:
            instance.stripe_monthly_price_id = ''
            update_fields.append('stripe_monthly_price_id')
        if yearly_changed and instance.stripe_yearly_price_id:
            instance.stripe_yearly_price_id = ''
            update_fields.append('stripe_yearly_price_id')
        if update_fields:
            instance.save(update_fields=update_fields)
        return instance


class UserSubscriptionSerializer(serializers.ModelSerializer):
    plan_title = serializers.CharField(source='plan.title', read_only=True)
    plan_tier = serializers.CharField(source='plan.tier_badge', read_only=True)
    plan_benefits = serializers.JSONField(source='plan.benefits', read_only=True)
    is_valid = serializers.BooleanField(read_only=True)
    entitlements = serializers.SerializerMethodField()

    class Meta:
        model = UserSubscription
        fields = [
            'id', 'status', 'billing_cycle', 'payment_source', 'plan', 'plan_title',
            'plan_tier', 'plan_benefits', 'is_valid', 'entitlements', 'started_at',
            'current_period_end', 'cancel_at_period_end', 'canceled_at',
            'environment', 'auto_renew_status', 'grace_period_expires_at',
            'in_retry_billing', 'last_verified_at', 'created_at',
        ]

    def get_entitlements(self, obj):
        if not obj or not obj.is_valid:
            return ["free_workouts", "basic_catalog"]
        return [
            "bespoke_workout_plans",
            "ai_equipment_scanner",
            "advanced_progress_analytics",
            "unlimited_workout_sessions",
            "custom_workout_routines",
            "priority_support",
        ]
        read_only_fields = fields


class CreateCheckoutSessionSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(required=True)
    billing_cycle = serializers.ChoiceField(choices=['monthly', 'yearly'], default='monthly')
    success_url = serializers.URLField(required=False, default='https://hawiisaac.com/subscription/success?session_id={CHECKOUT_SESSION_ID}')
    cancel_url = serializers.URLField(required=False, default='https://hawiisaac.com/subscription/cancel')
    payment_sheet = serializers.BooleanField(required=False, default=False)


class DirectSubscribeSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(required=True)
    billing_cycle = serializers.ChoiceField(choices=['monthly', 'yearly'], default='yearly')
    payment_method_id = serializers.CharField(required=True)
    save_card = serializers.BooleanField(required=False, default=True)


class VerifyGooglePlayPurchaseSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(required=False)
    billing_cycle = serializers.ChoiceField(choices=['monthly', 'yearly'], default='monthly')
    product_id = serializers.CharField(required=True)
    purchase_token = serializers.CharField(required=True)
    order_id = serializers.CharField(required=False, allow_blank=True, default='')
    package_name = serializers.CharField(required=False, allow_blank=True, default='')


class VerifyAppleAppStorePurchaseSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(required=False)
    billing_cycle = serializers.ChoiceField(choices=['monthly', 'yearly'], default='monthly')
    product_id = serializers.CharField(required=True)
    original_transaction_id = serializers.CharField(required=False, allow_blank=True, default='')
    transaction_id = serializers.CharField(required=False, allow_blank=True, default='')
    signed_transaction_info = serializers.CharField(required=False, allow_blank=True, default='')
    receipt_data = serializers.CharField(required=False, allow_blank=True, default='')


class InAppPurchaseTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = InAppPurchaseTransaction
        fields = [
            'id', 'store', 'product_id', 'transaction_id', 'original_transaction_id',
            'status', 'environment', 'purchase_date', 'expires_date', 'created_at',
        ]
        read_only_fields = fields


class RestorePurchasesItemSerializer(serializers.Serializer):
    store = serializers.ChoiceField(choices=['google_play', 'apple_app_store'])
    product_id = serializers.CharField(required=True)
    purchase_token = serializers.CharField(required=False, allow_blank=True, default='')
    original_transaction_id = serializers.CharField(required=False, allow_blank=True, default='')
    transaction_id = serializers.CharField(required=False, allow_blank=True, default='')
    signed_transaction_info = serializers.CharField(required=False, allow_blank=True, default='')


class RestorePurchasesSerializer(serializers.Serializer):
    purchases = serializers.ListField(
        child=RestorePurchasesItemSerializer(),
        required=True,
        allow_empty=False
    )


# ─── App Settings ─────────────────────────────────────────────────────────────

class AppSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppSettings
        fields = '__all__'
        read_only_fields = ['id', 'updated_at']


# ─── Admin Team ───────────────────────────────────────────────────────────────

class AdminTeamMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email')
    username = serializers.CharField(source='user.username', required=False)
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = AdminTeamMember
        fields = ['id', 'email', 'username', 'password', 'role', 'is_active', 'added_at']
        read_only_fields = ['id', 'added_at']

    def validate(self, attrs):
        if self.instance:
            attrs.pop('user', None)
            attrs.pop('password', None)
            return attrs

        user_data = attrs.get('user', {})
        email = user_data.get('email')
        User = get_user_model()
        existing_user = User.objects.filter(email__iexact=email).first()
        if not existing_user:
            if not user_data.get('username'):
                raise serializers.ValidationError({'username': 'Username is required for a new administrator.'})
            if not attrs.get('password'):
                raise serializers.ValidationError({'password': 'Password is required for a new administrator.'})
            if User.objects.filter(username__iexact=user_data['username']).exists():
                raise serializers.ValidationError({'username': 'A user with this username already exists.'})
        elif hasattr(existing_user, 'admin_profile'):
            raise serializers.ValidationError({'email': 'This user is already an admin team member.'})

        attrs['_existing_user'] = existing_user
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        User = get_user_model()
        user_data = validated_data.pop('user')
        password = validated_data.pop('password', None)
        existing_user = validated_data.pop('_existing_user', None)
        if existing_user:
            user = existing_user
        else:
            user = User.objects.create_user(
                email=user_data['email'],
                username=user_data['username'],
                password=password,
                is_verified=True,
                is_active=True,
            )
        user.is_staff = validated_data.get('is_active', True)
        user.is_active = True
        user.is_verified = True
        user.save(update_fields=['is_staff', 'is_active', 'is_verified'])
        return AdminTeamMember.objects.create(user=user, **validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('user', None)
        validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        instance.user.is_staff = instance.is_active
        instance.user.save(update_fields=['is_staff'])
        return instance


# ─── Admin Notifications ──────────────────────────────────────────────────────

class AdminNotificationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='notification.id', read_only=True)
    recipient = serializers.IntegerField(source='notification.recipient_id', read_only=True, allow_null=True)
    notification_type = serializers.CharField(source='notification.notification_type', read_only=True)
    type_display = serializers.SerializerMethodField()
    title = serializers.CharField(source='notification.title', read_only=True)
    message = serializers.CharField(source='notification.message', read_only=True)
    link = serializers.CharField(source='notification.link', read_only=True)
    metadata = serializers.JSONField(source='notification.metadata', read_only=True)
    created_at = serializers.DateTimeField(source='notification.created_at', read_only=True)

    class Meta:
        model = AdminNotificationReceipt
        fields = [
            'id', 'recipient', 'notification_type', 'type_display', 'title',
            'message', 'link', 'metadata', 'is_read', 'read_at', 'created_at',
        ]
        read_only_fields = fields

    def get_type_display(self, obj):
        return obj.notification.get_notification_type_display()


# ─── User Notifications ───────────────────────────────────────────────────────

class UserNotificationSerializer(serializers.ModelSerializer):
    time_display = serializers.SerializerMethodField()
    type_display = serializers.CharField(source='get_notification_type_display', read_only=True)

    class Meta:
        model = UserNotification
        fields = [
            'id', 'notification_type', 'type_display', 'title', 'message',
            'link', 'metadata', 'is_read', 'read_at', 'created_at', 'time_display',
        ]
        read_only_fields = ['id', 'created_at', 'time_display']

    @extend_schema_field(serializers.CharField())
    def get_time_display(self, obj):
        if obj.created_at:
            # Formats as "TUE, 7:30 PM" as shown in mobile screen design
            return obj.created_at.strftime('%a, %I:%M %p').upper().replace(' 0', ' ')
        return ''

