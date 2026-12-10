import random
import string
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail
from django.conf import settings
from dashboard.permissions import can_access_admin_api
from django.utils import timezone
from django.db import transaction

from drf_spectacular.utils import extend_schema, OpenApiResponse, inline_serializer
from rest_framework import status, serializers as rf_serializers
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

import requests as http_requests

from .models import OTPCode, UserUnits, UserProfile, UserWorkoutProfile
from .serializers import (
    SignupSerializer, VerifyEmailSerializer, ResendOTPSerializer,
    UserUnitsSerializer, UserWorkoutProfileSerializer, LoginSerializer, LoginResponseSerializer,
    ForgotPasswordSerializer, VerifyResetOTPSerializer, ResetPasswordSerializer,
    ChangePasswordSerializer, UserProfileSerializer, PrivacySerializer,
    DeleteAccountSerializer,
    AppleLoginSerializer, AppleLoginResponseSerializer, AppleAuthSerializer,
    GoogleAuthSerializer, GoogleLoginResponseSerializer,
)
from .apple_login_service import AppleAuthService, AppleAuthError


User = get_user_model()


def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


def send_otp_email(email, code, subject='Verification Code'):
    send_mail(
        subject,
        f'Your code is: {code}',
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )


def get_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {'refresh': str(refresh), 'access': str(refresh.access_token)}


def get_admin_role(user):
    if not can_access_admin_api(user):
        return None
    profile = getattr(user, 'admin_profile', None)
    if profile and profile.is_active:
        return profile.role
    return 'superadmin' if user.is_superuser else 'admin'


# ─── Signup ───────────────────────────────────────────────────────────────────

class SignupView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=SignupSerializer, responses={201: OpenApiResponse(description='Verification code sent.')})
    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        code = generate_otp()
        OTPCode.objects.create(user=user, code=code, purpose='verify')
        send_otp_email(user.email, code, 'Verify your email')

        return Response({'detail': 'Verification code sent to your email.'}, status=status.HTTP_201_CREATED)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=VerifyEmailSerializer, responses={200: OpenApiResponse(description='Email verified.')})
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        otp = OTPCode.objects.filter(
            user=user, code=serializer.validated_data['code'],
            purpose='verify', is_used=False
        ).first()

        if not otp:
            return Response({'detail': 'Invalid or expired code.'}, status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save()
        user.is_verified = True
        user.is_active = True
        user.save()

        try:
            from dashboard.services import create_admin_notification, create_user_notification
            create_admin_notification(
                notification_type='new_user_registration',
                title='New User Registered',
                message=f'Athlete {user.username} ({user.email}) just verified their account.',
                link='/dashboard/users',
                metadata={'user_id': user.id, 'email': user.email, 'username': user.username},
                dedupe_key=f'user-registration:{user.id}',
            )
            create_user_notification(
                user=user,
                title='Welcome to Hawiisaac',
                message='Your account has been verified successfully. Start your first workout plan today.',
                notification_type='system',
                link='/workouts/'
            )
        except Exception:
            pass

        tokens = get_tokens(user)
        return Response({
            **tokens,
            'username': user.username,
            'role': 'admin' if can_access_admin_api(user) else 'user',
            'admin_role': get_admin_role(user),
        })


class ResendOTPView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ResendOTPSerializer, responses={200: OpenApiResponse(description='OTP resent.')})
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        code = generate_otp()
        OTPCode.objects.create(user=user, code=code, purpose='verify')
        send_otp_email(user.email, code, 'New Verification Code')

        return Response({'detail': 'New code sent.'})


# ─── Units ────────────────────────────────────────────────────────────────────

class SelectUnitsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserUnitsSerializer)
    def get(self, request):
        units, _ = UserUnits.objects.get_or_create(user=request.user)
        return Response(UserUnitsSerializer(units).data)

    @extend_schema(request=UserUnitsSerializer, responses=UserUnitsSerializer)
    def put(self, request):
        units, _ = UserUnits.objects.get_or_create(user=request.user)
        serializer = UserUnitsSerializer(units, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(request=UserUnitsSerializer, responses=UserUnitsSerializer)
    def patch(self, request):
        units, _ = UserUnits.objects.get_or_create(user=request.user)
        serializer = UserUnitsSerializer(units, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserWorkoutProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserWorkoutProfileSerializer)
    def get(self, request):
        profile = UserWorkoutProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response({
                'goal': None,
                'level': None,
                'location': None,
                'workout_days': None,
                'session_duration': None,
                'is_completed': False,
            })
        return Response(UserWorkoutProfileSerializer(profile).data)

    @extend_schema(request=UserWorkoutProfileSerializer, responses=UserWorkoutProfileSerializer)
    def put(self, request):
        profile = UserWorkoutProfile.objects.filter(user=request.user).first()
        if profile:
            serializer = UserWorkoutProfileSerializer(profile, data=request.data, partial=True)
        else:
            serializer = UserWorkoutProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data)

    @extend_schema(request=UserWorkoutProfileSerializer, responses=UserWorkoutProfileSerializer)
    def patch(self, request):
        return self.put(request)


# ─── Login ────────────────────────────────────────────────────────────────────

class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses={200: LoginResponseSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.check_password(serializer.validated_data['password']):
            return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_verified:
            return Response({'detail': 'Email not verified.'}, status=status.HTTP_403_FORBIDDEN)

        tokens = get_tokens(user)
        return Response({
            **tokens,
            'username': user.username,
            'role': 'admin' if can_access_admin_api(user) else 'user',
            'admin_role': get_admin_role(user),
        })


# ─── Google OAuth & Social Auth Helpers ──────────────────────────────────────

GOOGLE_AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://www.googleapis.com/oauth2/v3/userinfo'
GOOGLE_TOKENINFO_URL = 'https://oauth2.googleapis.com/tokeninfo'


def _authenticate_or_create_social_user(email, full_name=''):
    """
    Common helper for Google and Apple social logins:
    - Finds existing user or generates unique username and creates new user.
    - Ensures is_active=True, is_verified=True.
    - Creates/updates UserProfile with full_name.
    - Ensures UserUnits exists.
    - Returns JWT tokens and user metadata.
    """
    with transaction.atomic():
        user = User.objects.filter(email=email).first()
        created = False

        if not user:
            base_username = email.split('@')[0][:30] or 'user'
            username = base_username
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base_username}_{counter}"
                counter += 1

            user = User.objects.create(
                email=email,
                username=username,
                is_active=True,
                is_verified=True,
                gender='male',
            )
            user.set_unusable_password()
            user.save()
            created = True

            profile, _ = UserProfile.objects.get_or_create(user=user)
            if full_name:
                profile.name = full_name
                profile.save()
            UserUnits.objects.get_or_create(user=user)
        else:
            needs_save = False
            if not user.is_active:
                user.is_active = True
                needs_save = True
            if not user.is_verified:
                user.is_verified = True
                needs_save = True
            if needs_save:
                user.save()

            profile, _ = UserProfile.objects.get_or_create(user=user)
            if full_name and not profile.name:
                profile.name = full_name
                profile.save()
            UserUnits.objects.get_or_create(user=user)

    tokens = get_tokens(user)
    return {
        **tokens,
        'username': user.username,
        'role': 'admin' if can_access_admin_api(user) else 'user',
        'created': created,
        'user_id': user.id,
        'email': user.email,
    }


def _verify_google_payload(data):
    """
    Extracts email and name from Google data:
    Accepts id_token, access_token, or authorization code.
    Returns (email, name) or raises ValueError with error message.
    """
    id_token = data.get('id_token', '').strip()
    access_token = data.get('access_token', '').strip()
    code = data.get('code', '').strip()

    if id_token:
        try:
            resp = http_requests.get(
                GOOGLE_TOKENINFO_URL,
                params={'id_token': id_token},
                timeout=10
            )
        except http_requests.RequestException as e:
            raise ValueError(f"Network error verifying Google ID token: {e}")

        if resp.status_code != 200:
            raise ValueError("Invalid Google ID token.")
        info = resp.json()
        email = info.get('email')
        name = info.get('name', '')
        if not email:
            raise ValueError("Google ID token did not contain an email.")
        return email, name

    if access_token:
        try:
            resp = http_requests.get(
                GOOGLE_USERINFO_URL,
                headers={'Authorization': f'Bearer {access_token}'},
                timeout=10
            )
        except http_requests.RequestException as e:
            raise ValueError(f"Network error fetching Google user info: {e}")

        if resp.status_code != 200:
            raise ValueError("Invalid Google access token.")
        info = resp.json()
        email = info.get('email')
        name = info.get('name', '')
        if not email:
            raise ValueError("Google account has no email.")
        return email, name

    if code:
        try:
            token_resp = http_requests.post(GOOGLE_TOKEN_URL, data={
                'code': code,
                'client_id': settings.GOOGLE_CLIENT_ID,
                'client_secret': settings.GOOGLE_CLIENT_SECRET,
                'redirect_uri': settings.GOOGLE_REDIRECT_URI,
                'grant_type': 'authorization_code',
            }, timeout=10)
        except http_requests.RequestException as e:
            raise ValueError(f"Network error exchanging Google code: {e}")

        if token_resp.status_code != 200:
            raise ValueError(f"Failed to exchange Google code: {token_resp.text}")

        acc_token = token_resp.json().get('access_token')
        if not acc_token:
            raise ValueError("No access token returned from Google.")

        try:
            userinfo_resp = http_requests.get(
                GOOGLE_USERINFO_URL,
                headers={'Authorization': f'Bearer {acc_token}'},
                timeout=10
            )
        except http_requests.RequestException as e:
            raise ValueError(f"Network error fetching Google user info: {e}")

        if userinfo_resp.status_code != 200:
            raise ValueError("Failed to fetch user info from Google.")
        info = userinfo_resp.json()
        email = info.get('email')
        name = info.get('name', '')
        if not email:
            raise ValueError("Google account has no email.")
        return email, name

    raise ValueError("One of id_token, access_token, or code must be provided.")


class GoogleLoginView(APIView):
    """
    Google Authentication for Mobile (Flutter) and Web:
    - POST: Mobile sends {id_token: '...'} or {access_token: '...'} or {code: '...'}.
    - GET: Web redirect to Google consent screen.
    """
    permission_classes = [AllowAny]

    @extend_schema(responses={302: OpenApiResponse(description='Redirects to Google OAuth.')})
    def get(self, request):
        from urllib.parse import urlencode
        from django.shortcuts import redirect

        params = urlencode({
            'client_id': settings.GOOGLE_CLIENT_ID,
            'redirect_uri': settings.GOOGLE_REDIRECT_URI,
            'response_type': 'code',
            'scope': 'openid email profile',
            'access_type': 'online',
        })
        return redirect(f'{GOOGLE_AUTH_URL}?{params}')

    @extend_schema(request=GoogleAuthSerializer, responses={200: GoogleLoginResponseSerializer})
    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            email, name = _verify_google_payload(serializer.validated_data)
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        response_data = _authenticate_or_create_social_user(email=email, full_name=name)
        return Response(GoogleLoginResponseSerializer(response_data).data, status=status.HTTP_200_OK)


class GoogleCallbackView(APIView):
    """
    Google OAuth Callback:
    - GET: Web callback with ?code=...
    - POST: Mobile/Frontend token exchange with {code: '...'} or {id_token: '...'} or {access_token: '...'}
    """
    permission_classes = [AllowAny]

    @extend_schema(responses={200: GoogleLoginResponseSerializer})
    def get(self, request):
        code = request.query_params.get('code')
        if not code:
            return Response({'detail': 'Missing code.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            email, name = _verify_google_payload({'code': code})
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        response_data = _authenticate_or_create_social_user(email=email, full_name=name)
        return Response(GoogleLoginResponseSerializer(response_data).data, status=status.HTTP_200_OK)

    @extend_schema(request=GoogleAuthSerializer, responses={200: GoogleLoginResponseSerializer})
    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            email, name = _verify_google_payload(serializer.validated_data)
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        response_data = _authenticate_or_create_social_user(email=email, full_name=name)
        return Response(GoogleLoginResponseSerializer(response_data).data, status=status.HTTP_200_OK)


# ─── Apple Sign In ────────────────────────────────────────────────────────────

class AppleLoginAPIView(APIView):
    """
    Mobile sends Apple's identity_token (plus optional code, full_name, email).
    Backend verifies token with Apple's public keys, retrieves or creates the user
    (handled like Google login), and returns access & refresh tokens.
    """
    permission_classes = [AllowAny]

    @extend_schema(request=AppleLoginSerializer, responses={200: AppleLoginResponseSerializer})
    def post(self, request):
        serializer = AppleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        service = AppleAuthService()
        try:
            payload = service.verify_identity_token(data["identity_token"])
        except AppleAuthError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        apple_sub = payload.get("sub")
        if not apple_sub:
            return Response({"detail": "Could not retrieve user info from Apple."}, status=status.HTTP_400_BAD_REQUEST)

        # Apple provides email either in token payload or forwarded on first sign-in
        email = payload.get("email") or data.get("email")
        if not email:
            email = f"{apple_sub}@privaterelay.appleid.com"

        full_name = data.get("full_name", "").strip()

        response_data = _authenticate_or_create_social_user(email=email, full_name=full_name)

        # Optional: If authorization_code provided and service configured, attempt exchange
        auth_code = data.get("authorization_code")
        if auth_code and service.can_exchange_code():
            try:
                service.exchange_code_for_tokens(auth_code)
            except AppleAuthError:
                pass

        return Response(
            AppleLoginResponseSerializer(response_data).data,
            status=status.HTTP_200_OK,
        )


# Alias for backward compatibility
AppleLoginView = AppleLoginAPIView


# ─── Forgot / Reset Password ──────────────────────────────────────────────────

class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ForgotPasswordSerializer, responses={200: OpenApiResponse(description='Code sent if email exists.')})
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'If this email exists, a code has been sent.'})

        code = generate_otp()
        OTPCode.objects.create(user=user, code=code, purpose='reset')
        send_otp_email(user.email, code, 'Password Reset Code')

        return Response({'detail': 'If this email exists, a code has been sent.'})


class VerifyResetOTPView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=VerifyResetOTPSerializer, responses={200: OpenApiResponse(description='Code verified.')})
    def post(self, request):
        serializer = VerifyResetOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'Invalid code.'}, status=status.HTTP_400_BAD_REQUEST)

        otp = OTPCode.objects.filter(
            user=user, code=serializer.validated_data['code'],
            purpose='reset', is_used=False
        ).first()

        if not otp:
            return Response({'detail': 'Invalid or expired code.'}, status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save()
        return Response({'detail': 'Code verified successfully.'})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ResetPasswordSerializer, responses={200: OpenApiResponse(description='Password reset.')})
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = User.objects.get(email=serializer.validated_data['email'])
        except User.DoesNotExist:
            return Response({'detail': 'Invalid.'}, status=status.HTTP_400_BAD_REQUEST)

        otp = OTPCode.objects.filter(
            user=user, code=serializer.validated_data['code'],
            purpose='reset', is_used=False
        ).first()

        if not otp:
            return Response({'detail': 'Invalid or expired code.'}, status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save()
        user.set_password(serializer.validated_data['password'])
        user.save()

        return Response({'detail': 'Password reset successfully.'})


# ─── Profile ──────────────────────────────────────────────────────────────────

class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(responses=UserProfileSerializer)
    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response(UserProfileSerializer(profile, context={'request': request}).data)

    @extend_schema(request=UserProfileSerializer, responses=UserProfileSerializer)
    def patch(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        serializer = UserProfileSerializer(profile, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserProfileSerializer(profile, context={'request': request}).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, responses={200: OpenApiResponse(description='Password changed.')})
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data['old_password']):
            return Response({'detail': 'Old password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)

        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()
        return Response({'detail': 'Password changed successfully.'})


# ─── Settings ─────────────────────────────────────────────────────────────────

class PrivacySettingsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PrivacySerializer)
    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response(PrivacySerializer(profile).data)

    @extend_schema(request=PrivacySerializer, responses=PrivacySerializer)
    def patch(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        serializer = PrivacySerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Danger Zone ──────────────────────────────────────────────────────────────

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=inline_serializer('LogoutRequest', fields={'refresh': rf_serializers.CharField()}), responses={200: OpenApiResponse(description='Logged out.')})
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            pass
        return Response({'detail': 'Logged out successfully.'})


class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=DeleteAccountSerializer, responses={204: OpenApiResponse(description='Account deleted.')})
    def delete(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data['password']):
            return Response({'detail': 'Incorrect password.'}, status=status.HTTP_400_BAD_REQUEST)

        request.user.delete()
        return Response({'detail': 'Account deleted.'}, status=status.HTTP_204_NO_CONTENT)
