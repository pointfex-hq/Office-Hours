"""Authentication, approval and admin CMS APIs (JWT + bcrypt)."""
import json
import re

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from accounts.middleware import user_approved
from accounts.models import AIBehaviorConfig, Profile
from accounts.tokens import TokenError, issue_token_pair, user_from_token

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
        "approved": user.is_superuser or profile.is_approved,
        "is_active": user.is_active,
        "created_at": user.date_joined.isoformat(),
    }


def admin_required(view):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _error("unauthorized", "Sign in is required", 401)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        if not (request.user.is_superuser or profile.role == Profile.Role.ADMIN):
            return _error("forbidden", "Administrator access is required", 403)
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


def approved_required(view):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _error("unauthorized", "Sign in is required", 401)
        if not user_approved(request.user):
            return _error(
                "account_pending_approval",
                "Your account is waiting for administrator approval", 403,
            )
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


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
    # New accounts wait for administrator approval before they can use the service.
    profile, _ = Profile.objects.get_or_create(user=user)
    profile.role = Profile.Role.OWNER
    profile.approved = False
    profile.save(update_fields=["role", "approved"])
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


# ------------------------------------------------------------------- pages


@never_cache
@require_safe
def pending_page(request):
    return render(request, "pending.html")


@admin_required
@never_cache
@require_safe
def cms_page(request):
    return render(request, "cms.html")


# ------------------------------------------------------------------- CMS APIs


@admin_required
@require_safe
def cms_users(request):
    User = get_user_model()
    users = User.objects.select_related("profile").order_by("-date_joined")
    return JsonResponse(
        {
            "users": [
                {
                    "id": user.pk,
                    "email": user.email,
                    "name": user.get_full_name() or user.username,
                    "role": getattr(getattr(user, "profile", None), "role", "owner"),
                    "approved": user.is_superuser or getattr(
                        getattr(user, "profile", None), "is_approved", False
                    ),
                    "is_active": user.is_active,
                    "created_at": user.date_joined.isoformat(),
                }
                for user in users
            ]
        }
    )


@admin_required
@require_POST
def cms_approve(request, user_id):
    User = get_user_model()
    user = get_object_or_404(User, pk=user_id)
    profile, _ = Profile.objects.get_or_create(user=user)
    profile.approved = True
    profile.save(update_fields=["approved"])
    from messaging.models import AuditEvent

    AuditEvent.objects.create(
        actor=request.user, action="admin.approve", detail=f"user={user.pk} {user.email}"
    )
    return JsonResponse({"approved": True, "user_id": user.pk})


@admin_required
@require_POST
def cms_revoke(request, user_id):
    User = get_user_model()
    user = get_object_or_404(User, pk=user_id)
    if user.is_superuser:
        return _error("forbidden", "Cannot revoke a superuser", 403)
    profile, _ = Profile.objects.get_or_create(user=user)
    profile.approved = False
    profile.save(update_fields=["approved"])
    from messaging.models import AuditEvent

    AuditEvent.objects.create(
        actor=request.user, action="admin.revoke", detail=f"user={user.pk} {user.email}"
    )
    return JsonResponse({"approved": False, "user_id": user.pk})


# ------------------------------------------------------------------- system settings


@admin_required
@require_safe
def cms_autopilot_master(request):
    from accounts.models import SystemSettings

    settings_obj = SystemSettings.get()
    return JsonResponse({"enabled": settings_obj.autopilot_master_enabled})


@admin_required
@require_POST
def cms_autopilot_master_toggle(request):
    from accounts.models import SystemSettings

    payload = _body(request) or {}
    settings_obj = SystemSettings.get()
    settings_obj.autopilot_master_enabled = bool(payload.get("enabled", not settings_obj.autopilot_master_enabled))
    settings_obj.save(update_fields=["autopilot_master_enabled", "updated_at"])
    from messaging.models import AuditEvent

    AuditEvent.objects.create(
        actor=request.user,
        action="admin.autopilot_master",
        detail=f"enabled={settings_obj.autopilot_master_enabled}",
    )
    return JsonResponse({"enabled": settings_obj.autopilot_master_enabled})
