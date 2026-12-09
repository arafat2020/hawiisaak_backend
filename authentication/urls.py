from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    SignupView, VerifyEmailView, ResendOTPView,
    SelectUnitsView, UserWorkoutProfileView, LoginView, GoogleLoginView, GoogleCallbackView,
    ForgotPasswordView, VerifyResetOTPView, ResetPasswordView,
    ProfileView, ChangePasswordView,
    PrivacySettingsView, LogoutView, DeleteAccountView, AppleLoginAPIView,
)

urlpatterns = [
    # Signup & Verification
    path('signup/', SignupView.as_view(), name='signup'),
    path('verify-email/', VerifyEmailView.as_view(), name='verify-email'),
    path('resend-otp/', ResendOTPView.as_view(), name='resend-otp'),

    # Units & Workout Profile
    path('units/', SelectUnitsView.as_view(), name='units'),
    path('workout-profile/', UserWorkoutProfileView.as_view(), name='workout-profile'),

    # Login
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

    # Google
    path('google/', GoogleLoginView.as_view(), name='google-login'),
    path('google/callback/', GoogleCallbackView.as_view(), name='google-callback'),

    # Apple
    path('apple/', AppleLoginAPIView.as_view(), name='apple-login'),

    # Password Reset
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('verify-reset-otp/', VerifyResetOTPView.as_view(), name='verify-reset-otp'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),

    # Profile
    path('profile/', ProfileView.as_view(), name='profile'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),

    # Settings
    path('settings/privacy/', PrivacySettingsView.as_view(), name='privacy-settings'),

    # Danger Zone
    path('logout/', LogoutView.as_view(), name='logout'),
    path('delete-account/', DeleteAccountView.as_view(), name='delete-account'),
]
