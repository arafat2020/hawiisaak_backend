from drf_spectacular.utils import extend_schema_field
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import UserUnits, UserProfile, UserWorkoutProfile

User = get_user_model()


class SignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ['email', 'password', 'username', 'gender', 'date_of_birth']

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class VerifyEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6)


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()


class UserUnitsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserUnits
        fields = ['weight', 'distance', 'body_measurements']


class UserWorkoutProfileSerializer(serializers.ModelSerializer):
    is_completed = serializers.SerializerMethodField()

    class Meta:
        model = UserWorkoutProfile
        fields = ['goal', 'level', 'location', 'workout_days', 'session_duration', 'is_completed']
        extra_kwargs = {
            'goal': {'required': False, 'allow_null': True, 'allow_blank': True},
            'level': {'required': False, 'allow_null': True, 'allow_blank': True},
            'location': {'required': False, 'allow_null': True, 'allow_blank': True},
            'workout_days': {'required': False, 'allow_null': True},
            'session_duration': {'required': False, 'allow_null': True},
        }

    def get_is_completed(self, obj):
        if not obj:
            return False
        return bool(
            obj.goal and str(obj.goal).strip()
            and obj.level and str(obj.level).strip()
            and obj.location and str(obj.location).strip()
            and obj.workout_days is not None and obj.workout_days > 0
            and obj.session_duration is not None and obj.session_duration > 0
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    username = serializers.CharField()
    role = serializers.CharField()
    admin_role = serializers.CharField(required=False, allow_null=True)


class GoogleAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=False, allow_blank=True, default='')
    access_token = serializers.CharField(required=False, allow_blank=True, default='')
    code = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if not attrs.get('id_token') and not attrs.get('access_token') and not attrs.get('code'):
            raise serializers.ValidationError('At least one of id_token, access_token, or code is required.')
        return attrs


class GoogleLoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    username = serializers.CharField(required=False)
    role = serializers.CharField(required=False)
    created = serializers.BooleanField(required=False)
    user_id = serializers.IntegerField(required=False)
    email = serializers.EmailField(allow_blank=True, required=False)


class AppleLoginSerializer(serializers.Serializer):
    identity_token = serializers.CharField(required=True, trim_whitespace=True)
    authorization_code = serializers.CharField(required=False, allow_blank=True, default='')
    full_name = serializers.CharField(required=False, allow_blank=True, default='')
    email = serializers.EmailField(required=False, allow_blank=True, default='')


class AppleLoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    username = serializers.CharField(required=False)
    role = serializers.CharField(required=False)
    created = serializers.BooleanField(required=False)
    user_id = serializers.IntegerField(required=False)
    email = serializers.EmailField(allow_blank=True, required=False)


AppleAuthSerializer = AppleLoginSerializer


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class VerifyResetOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6)


class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6)
    password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return data


class UserProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email', read_only=True)
    username = serializers.CharField(source='user.username', required=False)
    gender = serializers.CharField(source='user.gender', required=False, allow_null=True)
    date_of_birth = serializers.DateField(source='user.date_of_birth', required=False, allow_null=True)
    profile_image = serializers.SerializerMethodField()
    image = serializers.ImageField(write_only=True, required=False)

    class Meta:
        model = UserProfile
        fields = ['email', 'username', 'name', 'bio', 'gender', 'date_of_birth', 'profile_image', 'image']

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_profile_image(self, obj):
        if obj.profile_image:
            return obj.profile_image.url
        return None

    def update(self, instance, validated_data):
        image = validated_data.pop('image', None)
        user_data = validated_data.pop('user', {})
        for attr, value in user_data.items():
            setattr(instance.user, attr, value)
        if user_data:
            instance.user.save()

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # Support 'image' or 'profile_image' passed via files or data
        request = self.context.get('request')
        if not image and request:
            if hasattr(request, 'FILES'):
                image = request.FILES.get('image') or request.FILES.get('profile_image')
            if not image and hasattr(request, 'data'):
                candidate = request.data.get('image') or request.data.get('profile_image')
                if hasattr(candidate, 'file') or hasattr(candidate, 'read'):
                    image = candidate

        if image:
            instance.profile_image = image

        instance.save()
        return instance


class PrivacySerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['is_private']


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
