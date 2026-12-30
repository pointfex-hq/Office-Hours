"""Portal JSON APIs: connections, credentials, AI behavior and the inbox.

Every endpoint is protected: session users and Bearer JWTs are both accepted
by the JWT middleware chain. Provider secrets are stored encrypted and are
never echoed back to the browser.
"""
import json
import logging

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from accounts.models import AIBehaviorConfig
from ai.models import DraftBundle
from messaging.crypto import encrypt_text
from messaging.models import AuditEvent, Channel, ChannelAccount, InboundMessage
from messaging.services import delegation
from messaging.services.automation import persist_automation_script
from accounts.middleware import user_approved

SECRET_FIELDS = ("access_token", "app_secret", "client_secret", "refresh_token", "verify_token")
POLL_INTERVAL_CHOICES = (15, 30, 60, 120, 300)
logger = logging.getLogger(__name__)


def _body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except ValueError:
        return None


def _guard(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "unauthorized", "detail": "Sign in is required"}, status=401
        )
    if not user_approved(request.user):
        return JsonResponse(
            {"error": "account_pending_approval",
             "detail": "Your account is waiting for administrator approval"}, status=403
        )
    return None


def _account(request, account_id):
    return get_object_or_404(ChannelAccount, pk=account_id, owner=request.user)


def _redact(credentials):
    return {key: ("••••••••" if key in SECRET_FIELDS and value else value)
            for key, value in (credentials or {}).items()}


def _credential_fields(account):
    from messaging.crypto import CryptoError, decrypt_text

    try:
        raw = decrypt_text(account.credentials_ciphertext)
        data = json.loads(raw or "{}")
    except (CryptoError, ValueError):
        return []
    return sorted(data.keys()) if isinstance(data, dict) else []


def _credentials(account):
    """Decrypt stored provider credentials (never echoed back to clients)."""
    from messaging.crypto import CryptoError, decrypt_text

    try:
        data = json.loads(decrypt_text(account.credentials_ciphertext) or "{}")
    except (CryptoError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _connection_payload(account):
    return {
        "id": account.pk,
        "channel": account.channel,
        "account_id": account.account_ref,
        "connection_status": account.connection_status,
        "mode": account.mode,
        "mode_label": "Autopilot" if account.mode == "auto_send" else "Review",
        "is_paused": account.paused,
        "is_connected": account.connected,
        "dry_run": account.dry_run,
        "poll_interval_seconds": account.poll_interval_seconds,
        "last_polled_at": account.last_polled_at.isoformat() if account.last_polled_at else None,
        "policy_version": account.policy_version,
        "credential_fields": _credential_fields(account),
        "automation_script": account.automation_script_json or {},
        "updated_at": account.updated_at.isoformat(),
    }


def _badge(inbound):
    """Delivery/state badge exactly as shown in the review queue."""
    reservation = getattr(inbound, "reservation", None)
    bundle = getattr(inbound, "draft_bundle", None)
    action = inbound.review_actions.filter(active=True).order_by("-created_at").first()
    if inbound.flags and set(inbound.flags) & {"self", "bounce", "mailing_list", "automated"}:
        return "duplicate_suppressed"
    if reservation is not None:
        if reservation.hold_reason == "outside_service_window":
            return "blocked_24h_window"
        if reservation.hold_reason:
            return "held"
        if reservation.delivery == "cancelled":
            return "dismissed"
        if reservation.delivery in ("not_sent", "queued"):
            return "queued"
        return reservation.delivery
    if action is not None:
        return {"approve": "queued", "dismiss": "dismissed", "takeover": "takeover"}.get(
            action.action, "review"
        )
    if bundle is not None:
        return "review"
    return "review"


@require_safe
def connections(request):
    denied = _guard(request)
    if denied:
        return denied
    accounts = list(request.user.channel_accounts.order_by("pk"))
    return JsonResponse(
        {
            "connections": [_connection_payload(account) for account in accounts],
            "channel_limit": _channel_limit(request.user),
        }
    )


def _channel_limit(user):
    """Active channel limit; 0 means unlimited (open during the pilot)."""
    from packages.models import Subscription

    subscription = (
        Subscription.objects.filter(user=user, status="active").select_related("package").first()
    )
    if subscription is None:
        return 0
    return subscription.package.channel_limit


@require_POST
def connection_create(request):
    denied = _guard(request)
    if denied:
        return denied
    payload = _body(request)
    if payload is None:
        return JsonResponse({"error": "invalid_payload", "detail": "Body must be JSON"}, status=400)
    channel = str(payload.get("channel", "")).strip()
    account_ref = str(payload.get("account_id", "")).strip()
    credentials = payload.get("credentials") or {}
    if channel not in Channel.values or not account_ref:
        return JsonResponse(
            {"error": "invalid_connection", "detail": "Choose a channel and account ID"}, status=400
        )
    if not isinstance(credentials, dict):
        return JsonResponse({"error": "invalid_credentials"}, status=400)
    existing = ChannelAccount.objects.filter(channel=channel, account_ref=account_ref).first()
    channel_limit = _channel_limit(request.user)
    if (
        channel_limit > 0
        and existing is None
        and request.user.channel_accounts.count() >= channel_limit
    ):
        return JsonResponse(
            {"error": "channel_limit", "detail": "Your package limits active connections"}, status=409
        )
    if existing is not None and existing.owner_id != request.user.pk:
        return JsonResponse({"error": "account_taken"}, status=409)
    raw_token = ChannelAccount.issue_integration_token()
    if existing is None:
        account = delegation.register_channel(
            request.user, channel, account_ref, raw_token=raw_token
        )
    else:
        account = existing
        account.set_integration_token(raw_token)
    account.credentials_ciphertext = encrypt_text(json.dumps(credentials))
    # Provider credentials are not considered verified until the owner runs
    # the channel-specific connection test.
    account.connection_status = "pending"
    account.save(
        update_fields=[
            "integration_token_hash",
            "credentials_ciphertext",
            "connection_status",
            "updated_at",
        ]
    )
    script = persist_automation_script(account, raw_token=raw_token)
    AuditEvent.objects.create(
        actor=request.user,
        action="channel.save_credentials",
        detail=f"{account.channel}:{account.account_ref} status={account.connection_status}",
    )
    return JsonResponse(
        {"connection": _connection_payload(account), "automation_script": script}, status=201
    )


@require_POST
def connection_test(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    credentials = _credentials(account)
    required = ["access_token"] if account.channel == "whatsapp" else [
        "client_id",
        "client_secret",
        "refresh_token",
    ]
    if account.channel == "whatsapp":
        required.extend(["app_secret", "verify_token"])
    missing = [name for name in required if not credentials.get(name)]
    if missing:
        account.connection_status = "error"
        account.save(update_fields=["connection_status", "updated_at"])
        return JsonResponse(
            {
                "connection": _connection_payload(account),
                "status": "error",
                "detail": "Missing credential fields: " + ", ".join(missing),
            },
            status=400,
        )
    from messaging.providers import test_connection
    from messaging.adapters import TransportError

    try:
        test_connection(account)
    except TransportError:
        account.connection_status = "error"
        account.save(update_fields=["connection_status", "updated_at"])
        return JsonResponse(
            {
                "connection": _connection_payload(account),
                "status": "error",
                "detail": "Provider rejected the credentials or could not be reached.",
            },
            status=502,
        )
    account.connection_status = "connected"
    account.save(update_fields=["connection_status", "updated_at"])
    return JsonResponse(
        {
            "connection": _connection_payload(account),
            "status": "connected",
            "detail": "Credentials validated"
            + (" (DRY_RUN: no live provider call was made)" if account.dry_run is None else ""),
        }
    )


@require_POST
def connection_mode(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    payload = _body(request) or {}
    mode = str(payload.get("mode", "")).strip()
    if mode not in ChannelAccount.Mode.values:
        return JsonResponse({"error": "invalid_mode"}, status=400)
    if mode == ChannelAccount.Mode.AUTO_SEND:
        has_senders = account.allowlist.filter(kind="sender").exists()
        has_topics = account.allowlist.filter(kind="topic").exists()
        if not has_senders or not has_topics:
            return JsonResponse(
                {
                    "error": "allowlist_required",
                    "detail": "Set explicit sender and topic allowlists before enabling Autopilot.",
                },
                status=409,
            )
    delegation.set_mode(account, mode, request.user)
    return JsonResponse({"connection": _connection_payload(account)})


@require_POST
def connection_pause(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    payload = _body(request) or {}
    paused = bool(payload.get("paused", not account.paused))
    if paused:
        delegation.pause_channel(account, request.user)
    else:
        delegation.resume_channel(account, request.user)
    return JsonResponse({"connection": _connection_payload(account)})


@require_POST
def connection_poll_interval(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    if account.channel != Channel.GMAIL:
        return JsonResponse(
            {"error": "unsupported_channel", "detail": "Polling intervals apply to Gmail only"},
            status=400,
        )
    payload = _body(request)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "invalid_payload"}, status=400)
    interval = payload.get("poll_interval_seconds")
    if (
        isinstance(interval, bool)
        or not isinstance(interval, int)
        or interval not in POLL_INTERVAL_CHOICES
    ):
        return JsonResponse(
            {
                "error": "invalid_poll_interval",
                "detail": "Choose 15, 30, 60, 120 or 300 seconds",
            },
            status=400,
        )
    account.poll_interval_seconds = interval
    account.save(update_fields=["poll_interval_seconds", "updated_at"])
    AuditEvent.objects.create(
        actor=request.user,
        action="gmail.poll_interval",
        detail=f"account={account.pk} seconds={interval}",
    )
    return JsonResponse({"connection": _connection_payload(account)})


@require_POST
def connection_disconnect(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    delegation.disconnect_channel(account, request.user)
    return JsonResponse({"connection": _connection_payload(account)})


@require_safe
def connection_script(request, account_id):
    denied = _guard(request)
    if denied:
        return denied
    account = _account(request, account_id)
    return JsonResponse({"automation_script": account.automation_script_json or {}})


@require_safe
def ai_behavior(request):
    denied = _guard(request)
    if denied:
        return denied
    behavior, _ = AIBehaviorConfig.objects.get_or_create(user=request.user)
    from ai.adapters import DeterministicAdapter, get_adapter

    import os

    adapter = get_adapter()
    provider = adapter.name if not isinstance(adapter, DeterministicAdapter) else "deterministic (no API key configured)"
    return JsonResponse(
        {
            "persona": behavior.persona,
            "tone": behavior.tone,
            "knowledge_base_text": behavior.knowledge_base_text,
            "allowlist": behavior.effective_allowlist(),
            "exception_rules": behavior.effective_exceptions(),
            "updated_at": behavior.updated_at.isoformat(),
            "ai_provider": provider,
            "ai_model": os.getenv("AI_MODEL", "") or ("openai/gpt-oss-20b" if provider == "groq" else ""),
        }
    )


@require_POST
def ai_behavior_save(request):
    denied = _guard(request)
    if denied:
        return denied
    payload = _body(request)
    if payload is None:
        return JsonResponse({"error": "invalid_payload"}, status=400)
    behavior, _ = AIBehaviorConfig.objects.get_or_create(user=request.user)
    behavior.persona = str(payload.get("persona", behavior.persona))[:4000]
    behavior.tone = str(payload.get("tone", behavior.tone))[:64]
    behavior.knowledge_base_text = str(
        payload.get("knowledge_base_text", behavior.knowledge_base_text)
    )[:20000]
    allowlist = payload.get("allowlist")
    if isinstance(allowlist, dict):
        behavior.allowlist_json = {
            "senders": [str(s)[:190] for s in allowlist.get("senders", [])][:100],
            "topics": [str(t)[:64] for t in allowlist.get("topics", [])][:100],
        }
    exceptions = payload.get("exception_rules")
    if isinstance(exceptions, list):
        behavior.exception_rules_json = [str(e)[:64] for e in exceptions][:50]
    behavior.save()
    # The allowlist governs live autopilot: propagate it to every connection.
    from messaging.services import delegation as delegation_service

    if isinstance(allowlist, dict):
        for account in request.user.channel_accounts.all():
            delegation_service.set_allowlist(
                account, "sender", behavior.allowlist_json["senders"], request.user
            )
            delegation_service.set_allowlist(
                account, "topic", behavior.allowlist_json["topics"], request.user
            )
            if not behavior.allowlist_json["senders"] or not behavior.allowlist_json["topics"]:
                if account.mode == ChannelAccount.Mode.AUTO_SEND:
                    delegation_service.set_mode(
                        account, ChannelAccount.Mode.REVIEW, request.user
                    )
    AuditEvent.objects.create(actor=request.user, action="ai.behavior_saved", detail="")
    return JsonResponse({"saved": True})


@require_safe
def inbox_feed(request):
    denied = _guard(request)
    if denied:
        return denied
    items = []
    messages = (
        InboundMessage.objects.filter(account__owner=request.user)
        .select_related("account", "conversation", "sender")
        .prefetch_related("drafts", "review_actions")
        .order_by("-created_at")[:100]
    )
    for inbound in messages:
        bundle = getattr(inbound, "draft_bundle", None)
        reservation = getattr(inbound, "reservation", None)
        latest_draft = inbound.drafts.first()
        reply = ""
        if bundle is not None and bundle.final_body:
            reply = bundle.final_body
        elif latest_draft is not None:
            reply = latest_draft.body
        items.append(
            {
                "inbound_id": inbound.pk,
                "channel": inbound.channel,
                "mode": inbound.account.mode,
                "sender": inbound.sender.sender_ref,
                "body": inbound.text,
                "flags": inbound.flags or [],
                "received_at": inbound.received_at.isoformat(),
                "conversation_id": inbound.conversation.provider_conversation_id,
                "badge": _badge(inbound),
                "reason": (reservation.hold_reason if reservation and reservation.hold_reason else ""),
                "delivery": reservation.delivery if reservation else "not_sent",
                "revision": latest_draft.revision if latest_draft else 0,
                "bundle": bundle.as_review_payload() if bundle else None,
                "final_body": bundle.final_body if bundle else "",
                "reply": reply[:400],
                "recommended": bundle.recommended_option if bundle else "",
                "ai_reason": bundle.reason if bundle else "",
                "sent_at": reservation.submitted_at.isoformat()
                if reservation and reservation.submitted_at
                else None,
            }
        )
    return JsonResponse({"items": items, "count": len(items)})


@require_POST
def scan_now(request):
    """On-demand scan: fetch the latest 40 inbox mails for the owner's connections."""
    denied = _guard(request)
    if denied:
        return denied
    from office_hours.management.commands.poll_gmail import poll_account

    accounts = request.user.channel_accounts.filter(channel="gmail", connected=True)
    totals = {"scanned": 0, "ingested": 0, "errors": []}
    details = []
    for account in accounts:
        try:
            result = poll_account(account, force_recent=True)
        except Exception as error:
            logger.warning(
                "Manual Gmail scan failed for account pk=%s (%s)",
                account.pk,
                type(error).__name__,
            )
            result = {
                "scanned": 0,
                "ingested": 0,
                "errors": ["Mailbox scan failed; please try again or contact support."],
            }
        totals["scanned"] += result["scanned"]
        totals["ingested"] += result["ingested"]
        totals["errors"].extend(result["errors"])
        details.append({"account": account.account_ref, **result})
    return JsonResponse(
        {"scanned": totals["scanned"], "ingested": totals["ingested"], "errors": totals["errors"], "details": details}
    )


@require_safe
def audit_feed(request):
    denied = _guard(request)
    if denied:
        return denied
    events = AuditEvent.objects.filter(
        inbound__account__owner=request.user
    ).select_related("inbound", "actor").order_by("-created_at")[:60]
    if not events:
        events = AuditEvent.objects.filter(actor=request.user).order_by("-created_at")[:60]
    return JsonResponse(
        {
            "events": [
                {
                    "action": event.action,
                    "detail": event.detail,
                    "delivery_state": event.delivery_state,
                    "provider_id": event.provider_id,
                    "revision": event.revision,
                    "created_at": event.created_at.isoformat(),
                    "inbound_id": event.inbound_id,
                }
                for event in events
            ]
        }
    )


@require_safe
def history_feed(request):
    """Full message history: every inbound message and what became of it."""
    denied = _guard(request)
    if denied:
        return denied
    items = []
    messages = (
        InboundMessage.objects.filter(account__owner=request.user)
        .select_related("account", "conversation", "sender")
        .prefetch_related("drafts", "review_actions")
        .order_by("-created_at")[:200]
    )
    for inbound in messages:
        bundle = getattr(inbound, "draft_bundle", None)
        reservation = getattr(inbound, "reservation", None)
        action = inbound.review_actions.filter(active=True).order_by("-created_at").first()
        badge_value = _badge(inbound)
        if reservation is not None and reservation.delivery in ("accepted", "delivered"):
            decision = "auto_sent" if reservation.path == "automatic" else "sent"
        elif badge_value == "duplicate_suppressed":
            decision = "suppressed"
        elif badge_value in ("held", "blocked_24h_window"):
            decision = "held"
        elif badge_value in ("dismissed", "takeover"):
            decision = badge_value
        else:
            decision = "review"
        items.append(
            {
                "inbound_id": inbound.pk,
                "channel": inbound.channel,
                "sender": inbound.sender.sender_ref,
                "body": inbound.text[:400],
                "received_at": inbound.received_at.isoformat(),
                "badge": badge_value,
                "decision": decision,
                "hold_reason": (reservation.hold_reason if reservation else ""),
                "option": (bundle.selected_option or bundle.recommended_option)
                if bundle
                else "",
                "recommended": bundle.recommended_option if bundle else "",
                "ai_reason": bundle.reason if bundle else "",
                "generator": bundle.generator if bundle else "",
                "reply": (bundle.final_body if bundle and bundle.final_body else "")
                or (reservation.inbound.drafts.first().body if reservation and reservation.inbound.drafts.exists() else ""),
                "delivery": reservation.delivery if reservation else "not_sent",
                "provider_id": reservation.outbound_provider_id if reservation else "",
                "sent_at": reservation.submitted_at.isoformat()
                if reservation and reservation.submitted_at
                else None,
                "reviewed_at": action.created_at.isoformat() if action else None,
            }
        )
    return JsonResponse({"items": items, "count": len(items)})
