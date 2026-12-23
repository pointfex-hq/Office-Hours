"""Authentication and profile APIs (bcrypt passwords, JWT sessions)."""
import json
import re

from django.contrib.auth import authenticate, get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from accounts.models import AIBehaviorConfig, Profile
from accounts.tokens import (
    TokenError,
    issue_token_pair,
    user_from_token,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except ValueError:
        return None


def _error(code, detail, status=400):
    return JsonResponse({"error": code, "detail": detail}, status=status)


def _identity(user):
    profile, _ = Profile.objects.get_or_create(user=user)
    return {
        "id": user.pk,
        "email": user.email,
        "name": user.get_full_name() or user.username,
        "role": profile.role,
        "is_active": user.is_active,
        "created_at": user.date_joined.isoformat(),
    }


@csrf_exempt
@require_POST
def register(request):
    payload = _body(request)
    if payload is None:
        return _error("invalid_payload", "Body must be JSON")
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    name = str(payload.get("name", "")).strip()
    if not EMAIL_RE.match(email):
        return _error("invalid_email", "Enter a valid email address")
    if len(password) < 10:
        return _error("weak_password", "Use at least 10 characters")
    User = get_user_model()
    if User.objects.filter(email__iexact=email).exists():
        return _error("email_taken", "An account with this email already exists", 409)
    username = email.split("@", 1)[0]
    base, counter = username, 1
    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base}{counter}"
    user = User.objects.create_user(
        username=username, email=email, password=password
    )
    if name:
        user.first_name = name
        user.save(update_fields=["first_name"])
    Profile.objects.create(user=user, role=Profile.Role.OWNER)
    AIBehaviorConfig.objects.get_or_create(user=user)
    from django.contrib.auth import login as session_login

    session_login(request, user)
    tokens = issue_token_pair(user)
    return JsonResponse({"user": _identity(user), **tokens}, status=201)


@csrf_exempt
@require_POST
def login(request):
    payload = _body(request)
    if payload is None:
        return _error("invalid_payload", "Body must be JSON")
    email = str(payload.get("email", "")).strip()
    password = str(payload.get("password", ""))
    user = authenticate(request, username=email, password=password)
    if user is None:
        User = get_user_model()
        match = User.objects.filter(email__iexact=email).first()
        if match is not None:
            user = authenticate(request, username=match.get_username(), password=password)
    if user is None:
        return _error("invalid_credentials", "Email or password is incorrect", 401)
    if not user.is_active:
        return _error("inactive", "This account is disabled", 403)
    from django.contrib.auth import login as session_login

    session_login(request, user)
    return JsonResponse({"user": _identity(user), **issue_token_pair(user)})


@csrf_exempt
@require_POST
def refresh(request):
    payload = _body(request) or {}
    raw = str(payload.get("refresh", ""))
    if not raw:
        header = request.META.get("HTTP_AUTHORIZATION", "")
        raw = header[7:].strip() if header.lower().startswith("bearer ") else ""
    try:
        user = user_from_token(raw, expected_type="refresh")
    except TokenError as error:
        return _error("invalid_token", str(error), 401)
    return JsonResponse({"user": _identity(user), **issue_token_pair(user)})


@require_safe
def me(request):
    if not request.user.is_authenticated:
        return _error("unauthorized", "Sign in is required", 401)
    return JsonResponse({"user": _identity(request.user)})
