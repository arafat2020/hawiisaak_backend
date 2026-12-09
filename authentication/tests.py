from unittest.mock import patch
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from authentication.apple_login_service import AppleAuthError, AppleAuthService
from authentication.models import UserProfile, UserUnits

User = get_user_model()


class AppleLoginTests(APITestCase):
    def setUp(self):
        self.apple_url = "/api/auth/apple/"

    @patch.object(AppleAuthService, "verify_identity_token")
    def test_apple_login_new_user_success(self, mock_verify):
        mock_verify.return_value = {
            "sub": "001234.unique.apple.sub",
            "email": "appleuser@example.com",
        }

        payload = {
            "identity_token": "valid.mocked.identity.token",
            "full_name": "Johnny Appleseed",
            "email": "appleuser@example.com",
        }

        response = self.client.post(self.apple_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data["created"])
        self.assertEqual(data["email"], "appleuser@example.com")
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertIn("username", data)
        self.assertEqual(data["role"], "user")

        # Verify User model attributes
        user = User.objects.get(email="appleuser@example.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_verified)
        self.assertFalse(user.has_usable_password())

        # Verify UserProfile and UserUnits
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertEqual(user.profile.name, "Johnny Appleseed")
        self.assertTrue(UserUnits.objects.filter(user=user).exists())

    @patch.object(AppleAuthService, "verify_identity_token")
    def test_apple_login_existing_user_linking(self, mock_verify):
        mock_verify.return_value = {
            "sub": "005678.existing.apple.sub",
            "email": "existing@example.com",
        }

        # Create user beforehand (e.g. inactive from normal registration)
        existing_user = User.objects.create(
            email="existing@example.com",
            username="existing_user",
            is_active=False,
            is_verified=False,
        )

        payload = {
            "identity_token": "valid.mocked.identity.token",
            "full_name": "Updated Name",
        }

        response = self.client.post(self.apple_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertFalse(data["created"])
        self.assertEqual(data["user_id"], existing_user.id)
        self.assertEqual(data["email"], "existing@example.com")

        # Verify user is activated and verified
        existing_user.refresh_from_db()
        self.assertTrue(existing_user.is_active)
        self.assertTrue(existing_user.is_verified)
        self.assertEqual(existing_user.profile.name, "Updated Name")
        self.assertTrue(UserUnits.objects.filter(user=existing_user).exists())

    @patch.object(AppleAuthService, "verify_identity_token")
    def test_apple_login_without_email_uses_privaterelay(self, mock_verify):
        apple_sub = "009999.no.email.sub"
        mock_verify.return_value = {
            "sub": apple_sub,
        }

        payload = {
            "identity_token": "valid.mocked.identity.token",
        }

        # 1. First login creates user with privaterelay email
        response = self.client.post(self.apple_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        expected_email = f"{apple_sub}@privaterelay.appleid.com"
        self.assertTrue(data["created"])
        self.assertEqual(data["email"], expected_email)

        # 2. Subsequent login with same sub finds existing user
        response2 = self.client.post(self.apple_url, payload, format="json")
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        data2 = response2.json()
        self.assertFalse(data2["created"])
        self.assertEqual(data2["email"], expected_email)

    @patch.object(AppleAuthService, "verify_identity_token")
    def test_apple_login_invalid_token(self, mock_verify):
        mock_verify.side_effect = AppleAuthError("Invalid Apple identity token: Signature verification failed")

        payload = {
            "identity_token": "invalid.mocked.token",
        }

        response = self.client.post(self.apple_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.json())
        self.assertIn("Invalid Apple identity token", response.json()["detail"])

    def test_apple_login_missing_identity_token(self):
        response = self.client.post(self.apple_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("identity_token", response.json())


class GoogleLoginTests(APITestCase):
    def setUp(self):
        self.google_url = "/api/auth/google/"

    @patch("authentication.views.http_requests.get")
    def test_google_login_new_user_success(self, mock_get):
        mock_response = mock_get.return_value
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "email": "googlenew@example.com",
            "name": "Google User",
            "sub": "1234567890",
            "aud": "mock_client_id",
        }

        response = self.client.post(
            self.google_url,
            {"id_token": "mocked.google.id.token"},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data["created"])
        self.assertEqual(data["email"], "googlenew@example.com")
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertEqual(data["role"], "user")

        user = User.objects.get(email="googlenew@example.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_verified)
        self.assertEqual(user.profile.name, "Google User")

    @patch("authentication.views.http_requests.get")
    def test_google_login_with_access_token_success(self, mock_get):
        mock_response = mock_get.return_value
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "email": "googleaccess@example.com",
            "name": "Access User",
            "sub": "9876543210",
        }

        response = self.client.post(
            self.google_url,
            {"access_token": "ya29.mocked.access.token"},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data["created"])
        self.assertEqual(data["email"], "googleaccess@example.com")

    @patch("authentication.views.http_requests.get")
    def test_google_login_invalid_id_token(self, mock_get):
        mock_response = mock_get.return_value
        mock_response.status_code = 400

        response = self.client.post(
            self.google_url,
            {"id_token": "invalid.id.token"},
            format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.json())

    def test_google_login_empty_payload(self):
        response = self.client.post(self.google_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class UserPasswordAdminTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email='adminuser@example.com',
            password='AdminPass123',
            username='adminuser',
        )

    def test_user_password_automatically_hashed_on_save(self):
        user = User.objects.create(
            email='rawuser@example.com',
            password='StrongPass123',
        )
        self.assertNotEqual(user.password, 'StrongPass123')
        self.assertTrue(user.check_password('StrongPass123'))
        self.assertEqual(user.username, 'rawuser')

    def test_login_with_seeded_user_credentials(self):
        # user@gmail.com was seeded with StrongPass123 in migration 0004
        user = User.objects.get(email='user@gmail.com')
        self.assertTrue(user.check_password('StrongPass123'))
        response = self.client.post('/api/auth/login/', {
            'email': 'user@gmail.com',
            'password': 'StrongPass123',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.json())

    def test_admin_password_change_endpoint(self):
        target_user = User.objects.create(
            email='target@example.com',
            password='OldPassword123',
            is_active=True,
            is_verified=True,
        )
        self.client.force_login(self.admin)
        url = f'/admin/authentication/user/{target_user.id}/password/'
        get_res = self.client.get(url)
        self.assertEqual(get_res.status_code, 200)

        post_res = self.client.post(url, {
            'password1': 'NewStrongPassword123',
            'password2': 'NewStrongPassword123',
            'usable_password': 'true',
        }, follow=True)
        self.assertEqual(post_res.status_code, 200)
        target_user.refresh_from_db()
        self.assertTrue(target_user.check_password('NewStrongPassword123'))

    def test_admin_user_change_form_password_update(self):
        from authentication.admin import UserChangeForm
        target_user = User.objects.create(
            email='edit@example.com',
            password='InitialPassword123',
            is_active=True,
            is_verified=True,
        )
        form = UserChangeForm({
            'email': 'edit@example.com',
            'username': 'edit',
            'gender': 'male',
            'password': '',
            'is_active': True,
            'is_verified': True,
        }, instance=target_user)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertTrue(saved.check_password('InitialPassword123'))

        form2 = UserChangeForm({
            'email': 'edit@example.com',
            'username': 'edit',
            'gender': 'male',
            'password': 'UpdatedPassword456',
            'is_active': True,
            'is_verified': True,
        }, instance=target_user)
        self.assertTrue(form2.is_valid(), form2.errors)
        saved2 = form2.save()
        self.assertTrue(saved2.check_password('UpdatedPassword456'))

    def test_admin_user_creation_form(self):
        from authentication.admin import UserCreationForm
        form = UserCreationForm({
            'email': 'newcreated@example.com',
            'password': 'StrongPass123',
            'password_confirm': 'StrongPass123',
            'is_active': True,
            'is_verified': True,
        })
        self.assertTrue(form.is_valid(), form.errors)
        new_user = form.save()
        self.assertEqual(new_user.username, 'newcreated')
        self.assertTrue(new_user.check_password('StrongPass123'))
