"""JWT session tokens (access + refresh) for the platform APIs."""
import datetime as dt
import time

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model

ALGORITHM = "HS256"
ACCESS_SECONDS = 60 * 60
REFRESH_SECONDS = 60 * 60 * 24 * 14


class TokenError(Exception):
    code = "invalid_token"


def _secret():
    return getattr(settings, "JWT_SECRET", None) or settings.SECRET_KEY


def _issue(user, token_type, lifetime):
    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": str(user.pk),
        "type": token_type,
        "iat": int(time.time()),
        "exp": now + dt.timedelta(seconds=lifetime),
    }
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def issue_access_token(user):
    return _issue(user, "access", ACCESS_SECONDS)


def issue_refresh_token(user):
    return _issue(user, "refresh", REFRESH_SECONDS)


def issue_token_pair(user):
    return {
        "access": issue_access_token(user),
        "refresh": issue_refresh_token(user),
        "token_type": "Bearer",
        "expires_in": ACCESS_SECONDS,
    }


def decode_token(raw, *, expected_type="access"):
    try:
        payload = jwt.decode(raw, _secret(), algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as error:
        raise TokenError("Token expired") from error
    except jwt.InvalidTokenError as error:
        raise TokenError("Token invalid") from error
    if payload.get("type") != expected_type:
        raise TokenError("Token type mismatch")
    return payload


def user_from_token(raw, *, expected_type="access"):
    payload = decode_token(raw, expected_type=expected_type)
    User = get_user_model()
    try:
        user = User.objects.get(pk=int(payload["sub"]))
    except (KeyError, ValueError, User.DoesNotExist) as error:
        raise TokenError("Token subject unknown") from error
    if not user.is_active:
        raise TokenError("User inactive")
    return user
