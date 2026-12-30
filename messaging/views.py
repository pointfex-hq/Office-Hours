"""HTTP endpoints for integration intake and protected review operations.

- ``POST /api/intake/inbound`` authenticates the channel workflow with a
  bearer integration token, persists the message exactly once and only then
  acknowledges with the internal inbound ID.
- Review and dispatch endpoints require the instructor to be signed in
  (FR-01). No provider credentials or message bodies appear in responses
  beyond the drafts the owner already owns.
"""
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from messaging.models import (
    Channel,
    ChannelAccount,
    InboundMessage,
    OutboundReservation,
    ReplyDraft,
)
from messaging.services import approvals, dispatch, whatsapp
from messaging.services.intake import IntakeError, intake


def _json_body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except ValueError:
        return None


def _bearer_token(request):
    header = request.META.get("HTTP_AUTHORIZATION", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return ""


@csrf_exempt
@require_POST
def intake_inbound(request):
    payload = _json_body(request)
    if payload is None:
        return JsonResponse(
            {"error": "invalid_payload", "detail": "Body must be JSON"}, status=400
        )
    try:
        inbound, created = intake(payload, _bearer_token(request))
    except IntakeError as error:
        return JsonResponse(
            {"error": error.code, "detail": error.detail}, status=error.status
        )
    return JsonResponse(
        {
            "inbound_id": inbound.pk,
            "created": created,
            "replayed": not created,
            "channel": inbound.channel,
            "conversation_id": inbound.conversation.provider_conversation_id,
        },
        status=201 if created else 200,
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def whatsapp_webhook(request, account_ref):
    """Meta WhatsApp Cloud webhook endpoint (B5, B6, E10)."""
    account = ChannelAccount.objects.filter(
        channel=Channel.WHATSAPP, account_ref=account_ref
    ).first()
    if (
        account is None
        or not account.connected
        or account.connection_status != "connected"
    ):
        return JsonResponse(
            {"error": "account_unavailable", "detail": "WhatsApp account is unavailable"},
            status=409,
        )
    webhook_secrets = whatsapp.account_webhook_secrets(account)
    if request.method == "GET":
        try:
            challenge = whatsapp.verify_webhook_challenge(
                request.GET, verify_token=webhook_secrets["verify_token"]
            )
        except whatsapp.WebhookAuthError as error:
            return JsonResponse(
                {"error": error.code, "detail": error.detail}, status=error.status
            )
        return HttpResponse(challenge, content_type="text/plain")

    raw_body = request.body or b""
    signature = request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
    try:
        whatsapp.verify_webhook_signature(
            raw_body, signature, app_secret=webhook_secrets["app_secret"]
        )
    except whatsapp.WebhookAuthError as error:
        return JsonResponse(
            {"error": error.code, "detail": error.detail}, status=error.status
        )

    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except ValueError:
        return JsonResponse(
            {"error": "invalid_webhook_payload", "detail": "Body must be JSON"},
            status=400,
        )

    try:
        summary = whatsapp.process_whatsapp_webhook(payload, account=account)
    except (whatsapp.WebhookPayloadError, IntakeError) as error:
        return JsonResponse(
            {"error": error.code, "detail": error.detail}, status=error.status
        )
    return JsonResponse(summary, status=200)


@login_required
@require_POST
def review_draft(request, inbound_id):
    inbound = InboundMessage.objects.filter(pk=inbound_id, account__owner=request.user).first()
    if inbound is None:
        return JsonResponse({"error": "not_found"}, status=404)
    payload = _json_body(request)
    if not payload or not payload.get("body"):
        return JsonResponse({"error": "invalid_payload"}, status=400)
    draft = approvals.save_draft(
        inbound,
        body=payload["body"],
        evidence_ids=payload.get("evidence_ids", []),
        evidence_version=str(payload.get("evidence_version", "")),
        actor=request.user,
    )
    return JsonResponse({"inbound_id": inbound.pk, "revision": draft.revision}, status=201)


def _review_action(request, inbound_id, handler, status=200):
    inbound = InboundMessage.objects.filter(pk=inbound_id, account__owner=request.user).first()
    if inbound is None:
        return JsonResponse({"error": "not_found"}, status=404)
    payload = _json_body(request) or {}
    try:
        if handler is approvals.approve:
            revision = int(payload.get("revision", 0))
            result = handler(inbound, revision, actor=request.user)
            detail = {"revision": result.revision, "recipient": result.recipient}
        else:
            result = handler(inbound, actor=request.user)
            detail = {"cancelled_reservations": result}
    except approvals.ReviewError as error:
        return JsonResponse({"error": error.code}, status=400)
    return JsonResponse({"inbound_id": inbound.pk, **detail}, status=status)


@login_required
@require_POST
def review_approve(request, inbound_id):
    return _review_action(request, inbound_id, approvals.approve)


@login_required
@require_POST
def review_dismiss(request, inbound_id):
    return _review_action(request, inbound_id, approvals.dismiss)


@login_required
@require_POST
def review_takeover(request, inbound_id):
    return _review_action(request, inbound_id, approvals.takeover)


@login_required
@require_POST
def dispatch_now(request, inbound_id):
    """Reserve and submit one approved revision through its channel."""
    inbound = InboundMessage.objects.filter(pk=inbound_id, account__owner=request.user).first()
    if inbound is None:
        return JsonResponse({"error": "not_found"}, status=404)
    payload = _json_body(request)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "invalid_payload"}, status=400)
    try:
        revision = int(payload.get("revision", 0))
    except (TypeError, ValueError):
        return JsonResponse({"error": "invalid_revision"}, status=400)
    reply_all = payload.get("reply_all", False)
    if not isinstance(reply_all, bool):
        return JsonResponse({"error": "invalid_reply_all"}, status=400)
    if reply_all and inbound.channel != Channel.GMAIL:
        return JsonResponse(
            {"error": "unsupported_channel", "detail": "Reply all is available for Gmail only"},
            status=400,
        )
    approval = approvals.active_approval(inbound, revision)
    existing = OutboundReservation.objects.filter(inbound=inbound).first()
    try:
        if existing is not None:
            # One claim per inbound message: re-review rebinds, never duplicates.
            reservation = dispatch.rebind(
                existing, revision=revision, actor=request.user, approval=approval
            )
        else:
            reservation = dispatch.reserve(
                inbound,
                revision=revision,
                path=OutboundReservation.Path.MANUAL,
                actor=request.user,
                approval=approval,
            )
    except dispatch.DispatchError as error:
        return JsonResponse({"error": error.code, "detail": str(error)}, status=409)
    reservation.reply_all = reply_all
    reservation.save(update_fields=["reply_all", "updated_at"])
    try:
        reservation = dispatch.submit(reservation)
    except dispatch.NotDispatchable as error:
        return JsonResponse(
            {"error": error.code, "reason": error.reason,
             "reservation_id": reservation.pk, "delivery": reservation.delivery},
            status=409,
        )
    return JsonResponse(
        {
            "reservation_id": reservation.pk,
            "revision": reservation.revision,
            "delivery": reservation.delivery,
            "outbound_id": reservation.outbound_provider_id or None,
        }
    )


@login_required
@require_POST
def dispatch_reconcile(request, reservation_id):
    """Resolve an uncertain send. Unknown outcomes freeze until this runs."""
    reservation = OutboundReservation.objects.filter(pk=reservation_id, inbound__account__owner=request.user).first()
    if reservation is None:
        return JsonResponse({"error": "not_found"}, status=404)
    payload = _json_body(request) or {}
    try:
        reservation = dispatch.reconcile(
            reservation,
            outcome=str(payload.get("outcome", "")),
            provider_id=str(payload.get("outbound_id", "")),
            actor=request.user,
        )
    except dispatch.DispatchError as error:
        return JsonResponse({"error": error.code, "detail": str(error)}, status=409)
    return JsonResponse(
        {"reservation_id": reservation.pk, "delivery": reservation.delivery}
    )


def _after_ingest(inbound, created):
    """Kick off 3-option drafting and autopilot for newly ingested traffic."""
    if not created:
        return None
    from ai.drafting import on_inbound

    try:
        return on_inbound(inbound)
    except Exception:  # drafting must never break ingestion
        return None


@csrf_exempt
@require_http_methods(["GET", "POST"])
def whatsapp_webhook_root(request):
    """Meta WhatsApp Cloud webhook at the canonical ``/api/webhooks/whatsapp/``.

    The account is resolved from the payload metadata (phone_number_id), so a
    single Meta callback URL serves every business number.
    """
    if request.method == "GET":
        try:
            challenge = whatsapp.verify_webhook_challenge(request.GET)
        except whatsapp.WebhookAuthError as error:
            return JsonResponse(
                {"error": error.code, "detail": error.detail}, status=error.status
            )
        return HttpResponse(challenge, content_type="text/plain")

    raw_body = request.body or b""
    signature = request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
    try:
        whatsapp.verify_webhook_signature(raw_body, signature)
    except whatsapp.WebhookAuthError as error:
        return JsonResponse(
            {"error": error.code, "detail": error.detail}, status=error.status
        )
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except ValueError:
        return JsonResponse(
            {"error": "invalid_webhook_payload", "detail": "Body must be JSON"}, status=400
        )
    events = whatsapp.parse_webhook_events(payload)
    account_ref = ""
    if events["messages"]:
        account_ref = str(events["messages"][0][1].get("phone_number_id") or "")
    elif events["statuses"]:
        account_ref = str(events["statuses"][0][1].get("phone_number_id") or "")
    account = ChannelAccount.objects.filter(
        channel=Channel.WHATSAPP, account_ref=account_ref
    ).first()
    if account is None or not account.connected:
        return JsonResponse(
            {"error": "account_unavailable", "detail": "WhatsApp account is unavailable"},
            status=409,
        )
    summary = whatsapp.process_whatsapp_webhook(payload, account=account)
    drafts = []
    for inbound_id in summary["ingested"]:
        inbound = InboundMessage.objects.filter(pk=inbound_id).first()
        if inbound is not None:
            drafts.append(_after_ingest(inbound, True))
    summary["drafting"] = [item for item in drafts if item]
    return JsonResponse(summary)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def gmail_webhook(request):
    """Gmail Pub/Sub push endpoint (``/api/webhooks/gmail``).

    The push notification carries no message content; it signals new history
    for the mailbox. Content is fetched through the sync endpoint. A shared
    secret header is required and verified in constant time.
    """
    import hmac as hmac_module
    import os as os_module

    from messaging.services import gmail as gmail_service

    expected = os_module.getenv("GMAIL_WEBHOOK_SECRET", "") or ""
    if request.method == "GET":
        if not expected:
            return JsonResponse(
                {"error": "webhook_unauthorized", "detail": "GMAIL_WEBHOOK_SECRET is not configured"},
                status=403,
            )
        provided = request.META.get("HTTP_X_WEBHOOK_SECRET", "")
        if not hmac_module.compare_digest(str(provided), str(expected)):
            return JsonResponse(
                {"error": "webhook_unauthorized", "detail": "Webhook secret mismatch"}, status=403
            )
        return JsonResponse({"status": "ready"})

    if not expected:
        return JsonResponse(
            {"error": "webhook_unauthorized", "detail": "GMAIL_WEBHOOK_SECRET is not configured"},
            status=403,
        )
    provided = request.META.get("HTTP_X_WEBHOOK_SECRET", "")
    if not hmac_module.compare_digest(str(provided), str(expected)):
        return JsonResponse(
            {"error": "webhook_unauthorized", "detail": "Webhook secret mismatch"}, status=403
        )
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
        push = gmail_service.parse_pubsub_push(payload)
    except (ValueError, gmail_service.GmailWebhookError) as error:
        return JsonResponse(
            {"error": "invalid_gmail_payload", "detail": str(error)}, status=400
        )
    return JsonResponse({"status": "accepted", **push})


@csrf_exempt
@require_POST
def gmail_sync(request):
    """Manual sync/poll endpoint: ingest one or many Gmail message resources.

    Authenticated with the account's integration bearer token. Suppressed and
    replayed messages are reported without creating new rows.
    """
    from messaging.services import gmail as gmail_service
    from messaging.services.intake import authenticate_account

    payload = _json_body(request)
    if payload is None:
        return JsonResponse(
            {"error": "invalid_payload", "detail": "Body must be JSON"}, status=400
        )
    raw_token = _bearer_token(request)
    channel = payload.get("channel", "gmail")
    account_ref = str(payload.get("account_id", ""))
    try:
        account = authenticate_account(channel, account_ref, raw_token)
    except IntakeError as error:
        return JsonResponse(
            {"error": error.code, "detail": error.detail}, status=error.status
        )
    messages = payload.get("messages")
    if messages is None:
        messages = [payload.get("message") or {k: v for k, v in payload.items() if k != "message"}]
    ingested, replayed, suppressed, drafting = [], [], [], []
    for message in messages:
        if not isinstance(message, dict) or not message:
            continue
        inbound, created = gmail_service.ingest_gmail_message(message, account=account)
        if not created:
            replayed.append(inbound.pk)
            continue
        if {"self", "bounce", "mailing_list", "automated"} & set(inbound.flags or []):
            suppressed.append(inbound.pk)
            continue
        ingested.append(inbound.pk)
        drafting.append(_after_ingest(inbound, True))
    return JsonResponse(
        {
            "ingested": ingested,
            "replayed": replayed,
            "suppressed": suppressed,
            "drafting": [item for item in drafting if item],
        },
        status=201 if ingested else 200,
    )
