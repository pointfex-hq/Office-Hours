"""Package listing and activation APIs."""
import json

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_safe

from packages.models import Package, Subscription


def _body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except ValueError:
        return None


def _require_user(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "unauthorized", "detail": "Sign in is required"}, status=401
        )
    return None


@require_safe
def package_list(request):
    denied = _require_user(request)
    if denied:
        return denied
    active = (
        Subscription.objects.filter(user=request.user, status=Subscription.Status.ACTIVE)
        .select_related("package")
        .first()
    )
    return JsonResponse(
        {
            "packages": [package.as_card() for package in Package.objects.all()],
            "active": active.as_summary() if active else None,
        }
    )


@require_POST
def package_activate(request):
    denied = _require_user(request)
    if denied:
        return denied
    payload = _body(request) or {}
    code = str(payload.get("code", "")).strip()
    package = Package.objects.filter(code=code).first()
    if package is None:
        return JsonResponse(
            {"error": "unknown_package", "detail": "Select an existing package"}, status=400
        )
    with transaction.atomic():
        Subscription.objects.filter(
            user=request.user, status=Subscription.Status.ACTIVE
        ).update(status=Subscription.Status.CANCELLED)
        subscription = Subscription.objects.create(
            user=request.user, package=package, status=Subscription.Status.ACTIVE
        )
    return JsonResponse({"subscription": subscription.as_summary()}, status=201)
