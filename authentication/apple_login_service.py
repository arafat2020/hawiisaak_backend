import os
import time
import jwt
import requests
from django.conf import settings
from jwt import PyJWKClient

APPLE_ISSUER = "https://appleid.apple.com"
APPLE_KEYS_URL = "https://appleid.apple.com/auth/keys"
APPLE_TOKEN_URL = "https://appleid.apple.com/auth/token"

# Apple caps client_secret validity at 6 months (~180 days).
MAX_CLIENT_SECRET_LIFETIME = 15777000

# Reusable PyJWKClient with key caching
_jwk_client = PyJWKClient(APPLE_KEYS_URL, cache_keys=True, max_cached_keys=16)


class AppleAuthError(Exception):
    """Raised for any failure verifying or exchanging Apple tokens."""


class AppleAuthService:
    def __init__(self):
        self.team_id = getattr(settings, "APPLE_TEAM_ID", None)
        self.key_id = getattr(settings, "APPLE_KEY_ID", None)
        self.client_id = getattr(settings, "APPLE_CLIENT_ID", None) or getattr(settings, "APPLE_SERVICE_ID", None)
        self.private_key = self._load_private_key()

    def _load_private_key(self):
        # 1. From settings string / direct env
        key = getattr(settings, "APPLE_PRIVATE_KEY", None)
        if not key:
            key = os.environ.get("APPLE_PRIVATE_KEY") or os.environ.get("PRIVATE_KEY")

        if key and isinstance(key, str) and key.strip():
            # Handle potential escaped newlines in env variables
            return key.strip().replace("\\n", "\n")

        # 2. From file path if it exists
        key_path = getattr(settings, "APPLE_PRIVATE_KEY_PATH", None) or os.environ.get("APPLE_PRIVATE_KEY_PATH")
        if key_path and os.path.exists(key_path):
            try:
                with open(key_path, "r", encoding="utf-8") as f:
                    return f.read().strip()
            except Exception:
                pass

        return None

    def can_exchange_code(self) -> bool:
        """Returns True if the credentials needed for code exchange are configured."""
        return bool(self.team_id and self.key_id and self.client_id and self.private_key)

    def generate_client_secret(self, expiry_seconds: int = MAX_CLIENT_SECRET_LIFETIME) -> str:
        if not self.can_exchange_code():
            missing = []
            if not self.team_id:
                missing.append("APPLE_TEAM_ID")
            if not self.key_id:
                missing.append("APPLE_KEY_ID")
            if not self.client_id:
                missing.append("APPLE_CLIENT_ID / APPLE_SERVICE_ID")
            if not self.private_key:
                missing.append("APPLE_PRIVATE_KEY")
            raise AppleAuthError(f"Apple client_secret generation incomplete. Missing: {', '.join(missing)}")

        now = int(time.time())
        headers = {"alg": "ES256", "kid": self.key_id}
        payload = {
            "iss": self.team_id,
            "iat": now,
            "exp": now + min(expiry_seconds, MAX_CLIENT_SECRET_LIFETIME),
            "aud": APPLE_ISSUER,
            "sub": self.client_id,
        }
        try:
            return jwt.encode(payload, self.private_key, algorithm="ES256", headers=headers)
        except (ValueError, jwt.PyJWTError, Exception) as e:
            raise AppleAuthError(f"Failed to sign client_secret: {e}")

    def exchange_code_for_tokens(self, code: str) -> dict:
        client_secret = self.generate_client_secret()
        data = {
            "client_id": self.client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
        }
        try:
            response = requests.post(APPLE_TOKEN_URL, data=data, timeout=10)
        except requests.RequestException as e:
            raise AppleAuthError(f"Network error during Apple token exchange: {e}")

        if response.status_code != 200:
            raise AppleAuthError(f"Apple token exchange failed ({response.status_code}): {response.text}")
        return response.json()

    def refresh_tokens(self, refresh_token: str) -> dict:
        client_secret = self.generate_client_secret()
        data = {
            "client_id": self.client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        try:
            response = requests.post(APPLE_TOKEN_URL, data=data, timeout=10)
        except requests.RequestException as e:
            raise AppleAuthError(f"Network error during Apple token refresh: {e}")

        if response.status_code != 200:
            raise AppleAuthError(f"Apple token refresh failed ({response.status_code}): {response.text}")
        return response.json()

    def verify_identity_token(self, identity_token: str) -> dict:
        """
        Verifies Apple's signed identity token using Apple's public JWKS.
        Does NOT require private key credentials.
        """
        try:
            signing_key = _jwk_client.get_signing_key_from_jwt(identity_token)

            # Build list of valid audiences (Bundle ID and/or Services ID)
            valid_audiences = []
            if getattr(settings, "APPLE_CLIENT_ID", None):
                valid_audiences.append(settings.APPLE_CLIENT_ID)
            if getattr(settings, "APPLE_SERVICE_ID", None) and settings.APPLE_SERVICE_ID not in valid_audiences:
                valid_audiences.append(settings.APPLE_SERVICE_ID)

            decode_kwargs = {
                "algorithms": ["RS256"],
                "issuer": APPLE_ISSUER,
                "leeway": 60,
            }
            if valid_audiences:
                decode_kwargs["audience"] = valid_audiences

            payload = jwt.decode(
                identity_token,
                signing_key.key,
                **decode_kwargs,
            )
            return payload
        except jwt.PyJWTError as e:
            raise AppleAuthError(f"Invalid Apple identity token: {e}")
        except requests.RequestException as e:
            raise AppleAuthError(f"Could not fetch Apple's signing keys: {e}")
        except Exception as e:
            raise AppleAuthError(f"Failed to verify Apple identity token: {e}")
