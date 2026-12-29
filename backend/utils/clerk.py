"""Verifies Clerk session tokens and exposes them to DRF as authentication."""
import logging
import time

import jwt
import requests
from django.conf import settings
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

logger = logging.getLogger(__name__)

REFRESH_COOLDOWN_SECONDS = 60  # so made-up key IDs cannot make us flood Clerk

_keys: dict = {}
_last_fetch = None


def reset_key_cache() -> None:
    global _keys, _last_fetch
    _keys, _last_fetch = {}, None


def _signing_key(kid: str, issuer: str):
    global _keys, _last_fetch
    if kid not in _keys:
        now = time.monotonic()
        if _last_fetch is not None and now - _last_fetch < REFRESH_COOLDOWN_SECONDS:
            raise AuthenticationFailed("Unknown signing key")
        _last_fetch = now
        try:
            response = requests.get(f"{issuer}/.well-known/jwks.json", timeout=5)
            response.raise_for_status()
            _keys = {k["kid"]: jwt.algorithms.RSAAlgorithm.from_jwk(k) for k in response.json()["keys"]}
        except Exception as e:
            _last_fetch = None  # an outage is not an unknown key: retry on the next request
            logger.error("Could not load Clerk signing keys: %s", e)
            raise AuthenticationFailed("Could not verify token")
    if kid not in _keys:
        raise AuthenticationFailed("Unknown signing key")
    return _keys[kid]


def verify_clerk_token(token: str) -> dict:
    """Return the claims of a valid Clerk session token, or raise AuthenticationFailed."""
    if not settings.CLERK_FRONTEND_API:
        logger.error("CLERK_FRONTEND_API is not set, so no sign-in token can be verified")
        raise AuthenticationFailed("Sign-in is not configured")
    issuer = f"https://{settings.CLERK_FRONTEND_API}"
    try:
        kid = jwt.get_unverified_header(token).get("kid") or ""
        claims = jwt.decode(
            token, _signing_key(kid, issuer), algorithms=["RS256"], issuer=issuer,
            options={"require": ["exp", "iat", "iss", "sub"], "verify_aud": False}, leeway=10,
        )
    except jwt.InvalidTokenError as e:
        logger.warning("Rejected Clerk token: %s", e)
        raise AuthenticationFailed("Invalid token")
    # azp is the site the token was issued to. Clerk leaves it out for non-browser clients.
    if claims.get("azp") and claims["azp"] not in settings.CORS_ALLOWED_ORIGINS:
        logger.warning("Rejected Clerk token issued to %s", claims["azp"])
        raise AuthenticationFailed("Invalid token")
    if not claims["sub"]:
        raise AuthenticationFailed("Invalid token")
    return claims


class ClerkUser:
    """The verified shopper behind a request. `id` is the Clerk user ID."""
    is_authenticated = True

    def __init__(self, user_id: str):
        self.id = self.pk = user_id


class ClerkAuthentication(BaseAuthentication):
    """`Authorization: Bearer <session token>`. No header means anonymous; a bad token is a 401."""

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise AuthenticationFailed("Invalid token")
        try:
            token = parts[1].decode("ascii")
        except UnicodeDecodeError:
            raise AuthenticationFailed("Invalid token")
        return ClerkUser(verify_clerk_token(token)["sub"]), token

    def authenticate_header(self, request):
        return "Bearer"
