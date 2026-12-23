"""Draft-bundle APIs for the review queue (generate and select options)."""
import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_safe

from ai.drafting import generate_bundle, select_option
from messaging.models import InboundMessage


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


def _owned_inbound(request, inbound_id):
    return get_object_or_404(
        InboundMessage.objects.select_related("account", "conversation", "sender"),
        pk=inbound_id,
        account__owner=request.user,
    )


@require_POST
def generate(request, inbound_id):
    denied = _require_user(request)
    if denied:
        return denied
    inbound = _owned_inbound(request, inbound_id)
    payload = _body(request) or {}
    bundle, created = generate_bundle(inbound, force=bool(payload.get("force")))
    return JsonResponse({"created": created, **bundle.as_review_payload()}, status=201 if created else 200)


@require_POST
def select(request, inbound_id):
    denied = _require_user(request)
    if denied:
        return denied
    inbound = _owned_inbound(request, inbound_id)
    payload = _body(request) or {}
    try:
        bundle, draft = select_option(
            inbound,
            str(payload.get("option", "")),
            variables=payload.get("variables") or {},
            actor=request.user,
        )
    except ValueError as error:
        return JsonResponse({"error": "invalid_selection", "detail": str(error)}, status=400)
    return JsonResponse(
        {"revision": draft.revision, "final_body": bundle.final_body, **bundle.as_review_payload()}
    )


@require_safe
def bundle_state(request, inbound_id):
    denied = _require_user(request)
    if denied:
        return denied
    inbound = _owned_inbound(request, inbound_id)
    bundle = getattr(inbound, "draft_bundle", None)
    return JsonResponse(
        bundle.as_review_payload() if bundle else {"inbound_id": inbound.pk, "status": "empty"}
    )
