"""JWT session token generation and verification helpers."""
from datetime import datetime, timedelta, timezone
import uuid

import jwt
from django.conf import settings


class TokenError(Exception):
    """Raised when a JWT token is invalid or expired."""


def _build_token(user, token_type: str, lifetime: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "type": token_type,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user) -> str:
    """Create a short-lived JWT access token for the user."""
    return _build_token(
        user,
        token_type="access",
        lifetime=timedelta(minutes=settings.JWT_ACCESS_TOKEN_LIFETIME_MINUTES),
    )


def create_refresh_token(user) -> str:
    """Create a longer-lived JWT refresh token for the user."""
    return _build_token(
        user,
        token_type="refresh",
        lifetime=timedelta(days=settings.JWT_REFRESH_TOKEN_LIFETIME_DAYS),
    )


def create_token_pair(user) -> dict[str, str]:
    """Return both access and refresh JWT tokens."""
    return {
        "access": create_access_token(user),
        "refresh": create_refresh_token(user),
    }


def decode_token(token: str, expected_type: str = "access") -> dict:
    """Decode and validate a JWT token's signature, expiry, and type claim."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid token.") from exc

    if payload.get("type") != expected_type:
        raise TokenError(f"Expected {expected_type} token.")
    return payload
