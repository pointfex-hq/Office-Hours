"""Draft-bundle APIs for the review queue (generate and select options)."""
import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_safe

from ai.adapters import AIError
from ai.drafting import (
    REPLY_LENGTHS,
    REPHRASE_TONES,
    generate_bundle,
    rephrase_draft,
    select_option,
)
from accounts.middleware import user_approved
from messaging.models import AuditEvent, ChannelAccount, InboundMessage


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
def rephrase(request, inbound_id):
    denied = _require_user(request)
    if denied:
        return denied
    if not user_approved(request.user):
        return JsonResponse(
            {"error": "account_pending_approval", "detail": "Account approval is required"},
            status=403,
        )
    payload = _body(request)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "invalid_payload"}, status=400)
    current_draft = str(payload.get("current_draft") or "").strip()
    if not current_draft or len(current_draft) > 10000:
        return JsonResponse(
            {"error": "invalid_draft", "detail": "Reply text must be 1–10000 characters"},
            status=400,
        )
    tone = str(payload.get("tone") or "").strip().lower()
    length = str(payload.get("length") or "").strip().lower()
    if tone not in REPHRASE_TONES or length not in REPLY_LENGTHS:
        return JsonResponse(
            {"error": "invalid_style", "detail": "Choose a supported tone and reply length"},
            status=400,
        )
    inbound = _owned_inbound(request, inbound_id)
    if inbound.account.mode != ChannelAccount.Mode.REVIEW:
        return JsonResponse(
            {"error": "review_mode_required", "detail": "Rephrasing is available in Review mode"},
            status=409,
        )
    try:
        text = rephrase_draft(
            inbound, current_draft=current_draft, tone=tone, length=length
        )
    except ValueError as error:
        return JsonResponse({"error": "invalid_style", "detail": str(error)}, status=400)
    except AIError:
        return JsonResponse(
            {
                "error": "rephrase_unavailable",
                "detail": "The AI provider could not create a rewrite. Your current draft is unchanged.",
            },
            status=502,
        )
    AuditEvent.objects.create(
        inbound=inbound,
        actor=request.user,
        action="ai.rephrase",
        detail=f"tone={tone} length={length}",
    )
    return JsonResponse(
        {
            "text": text,
            "tone": tone,
            "length": length,
            "word_count": len(text.split()),
            "target_min_words": REPLY_LENGTHS[length][0],
            "target_max_words": REPLY_LENGTHS[length][1],
        }
    )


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
