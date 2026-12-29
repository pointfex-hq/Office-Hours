"""WhatsApp Business Cloud webhook verification, normalization and status receipts.

Implements WBS B5, B6, E6 and E10:
- Verify Meta subscription challenges and X-Hub-Signature-256 on raw payloads.
- Split inbound messages from delivery status callbacks (status updates never
  create conversations or inbound messages).
- Normalize 1:1 WhatsApp conversations and flag media-only messages for owner
  review.
- Reconcile outbound delivery receipts from provider status callbacks.
"""
from datetime import datetime, timezone as dt_timezone
import hashlib
import hmac
import json
import os

from django.db import transaction

from messaging.crypto import CryptoError, decrypt_text
from messaging.models import AuditEvent, Channel, OutboundReservation
from messaging.services import intake


class WebhookAuthError(Exception):
    """Raised when webhook challenge or signature verification fails."""

    status = 403
    code = "webhook_unauthorized"

    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


class WebhookPayloadError(Exception):
    """Raised when a webhook payload cannot be parsed into valid events."""

    status = 400
    code = "invalid_webhook_payload"

    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


_STATUS_TO_DELIVERY = {
    "sent": OutboundReservation.Delivery.ACCEPTED,
    "delivered": OutboundReservation.Delivery.DELIVERED,
    "read": OutboundReservation.Delivery.DELIVERED,
    "failed": OutboundReservation.Delivery.FAILED,
}


def account_webhook_secrets(account):
    """Return this channel account's webhook secrets, with legacy env fallback."""
    try:
        credentials = json.loads(decrypt_text(account.credentials_ciphertext) or "{}")
    except (CryptoError, ValueError):
        credentials = {}
    if not isinstance(credentials, dict):
        credentials = {}
    return {
        "verify_token": credentials.get("verify_token") or os.getenv("WHATSAPP_VERIFY_TOKEN", ""),
        "app_secret": credentials.get("app_secret") or os.getenv("WHATSAPP_APP_SECRET", ""),
    }


def verify_webhook_challenge(query_params, *, verify_token=None):
    """Verify Meta webhook subscription GET challenge."""
    expected = verify_token if verify_token is not None else os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    if not expected:
        raise WebhookAuthError("WHATSAPP_VERIFY_TOKEN is not configured")
    mode = query_params.get("hub.mode", "")
    token = query_params.get("hub.verify_token", "")
    challenge = query_params.get("hub.challenge", "")
    if mode != "subscribe" or not challenge:
        raise WebhookAuthError("Invalid subscription challenge parameters")
    if not hmac.compare_digest(str(token), str(expected)):
        raise WebhookAuthError("Webhook verify token mismatch")
    return str(challenge)


def verify_webhook_signature(raw_body, signature_header, *, app_secret=None):
    """Verify X-Hub-Signature-256 against the raw request body."""
    secret = app_secret if app_secret is not None else os.getenv("WHATSAPP_APP_SECRET", "")
    if not secret:
        raise WebhookAuthError("WHATSAPP_APP_SECRET is not configured")
    if not signature_header or not str(signature_header).startswith("sha256="):
        raise WebhookAuthError("Missing or malformed X-Hub-Signature-256")
    provided = str(signature_header).split("=", 1)[1].strip().lower()
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body if isinstance(raw_body, (bytes, bytearray)) else str(raw_body).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(provided, expected):
        raise WebhookAuthError("Invalid webhook signature")


def parse_webhook_events(payload):
    """Split a Meta WhatsApp Cloud webhook payload into inbound messages and statuses."""
    if not isinstance(payload, dict):
        raise WebhookPayloadError("Webhook payload must be a JSON object")
    entries = payload.get("entry")
    if not isinstance(entries, list):
        raise WebhookPayloadError("Webhook payload must include an entry list")

    messages = []
    statuses = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes", []) or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") or {}
            if not isinstance(value, dict):
                continue
            metadata = value.get("metadata") or {}
            for msg in value.get("messages", []) or []:
                if isinstance(msg, dict):
                    messages.append((msg, metadata))
            for status in value.get("statuses", []) or []:
                if isinstance(status, dict):
                    statuses.append((status, metadata))
    return {"messages": messages, "statuses": statuses}


def _unix_to_iso(raw_timestamp):
    try:
        epoch = int(str(raw_timestamp))
    except (TypeError, ValueError) as exc:
        raise WebhookPayloadError("WhatsApp message timestamp must be an integer") from exc
    return datetime.fromtimestamp(epoch, tz=dt_timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_whatsapp_message(message, metadata, *, account_ref=None):
    """Map one Meta WhatsApp inbound message to the /api/intake/inbound contract."""
    if not isinstance(message, dict):
        raise WebhookPayloadError("Message item must be an object")
    metadata = metadata or {}
    resolved_account = str(
        account_ref
        or metadata.get("phone_number_id")
        or metadata.get("display_phone_number")
        or ""
    ).strip()
    sender_id = str(message.get("from") or "").strip()
    provider_message_id = str(message.get("id") or "").strip()
    if not resolved_account or not sender_id or not provider_message_id:
        raise WebhookPayloadError("Message requires account, sender and message ID")

    msg_type = str(message.get("type") or "unknown").strip().lower()
    flags = []
    if msg_type == "text":
        body = str((message.get("text") or {}).get("body") or "").strip()
        if not body:
            body = "[empty text message]"
            flags.append("attachment")
    else:
        # Media-only or unsupported message types must be held for owner review (B6).
        media_obj = message.get(msg_type) if isinstance(message.get(msg_type), dict) else {}
        caption = str(media_obj.get("caption") or "").strip()
        body = caption or f"[{msg_type} message]"
        flags.append("attachment")

    return {
        "channel": Channel.WHATSAPP,
        "account_id": resolved_account,
        "conversation_id": f"wa:{resolved_account}:{sender_id}",
        "provider_message_id": provider_message_id,
        "sender_id": sender_id,
        "recipient_ids": [resolved_account],
        "received_at": _unix_to_iso(message.get("timestamp")),
        "text": body,
        "flags": flags,
    }


@transaction.atomic
def apply_status_callback(status_event, *, account):
    """Update an existing outbound reservation from a provider status callback.

    Status callbacks never create conversations or inbound messages (FR-06).
    """
    provider_msg_id = str(status_event.get("id") or "").strip()
    raw_status = str(status_event.get("status") or "").strip().lower()
    mapped = _STATUS_TO_DELIVERY.get(raw_status)
    if not provider_msg_id or not mapped:
        return {"matched": False, "status": raw_status or "unknown"}

    reservation = (
        OutboundReservation.objects.select_for_update()
        .filter(inbound__account=account, outbound_provider_id=provider_msg_id)
        .first()
    )
    if reservation is None:
        return {"matched": False, "status": raw_status}

    # Preserve monotonic progression: delivered is terminal for positive states.
    if (
        reservation.delivery == OutboundReservation.Delivery.DELIVERED
        and mapped == OutboundReservation.Delivery.ACCEPTED
    ):
        return {
            "matched": True,
            "reservation_id": reservation.pk,
            "delivery": reservation.delivery,
        }

    reservation.delivery = mapped
    reservation.save(update_fields=["delivery", "updated_at"])
    AuditEvent.objects.create(
        inbound=reservation.inbound,
        reservation=reservation,
        action="dispatch.status_callback",
        revision=reservation.revision,
        policy_version=reservation.policy_version,
        evidence_version=reservation.evidence_version,
        provider_id=provider_msg_id,
        delivery_state=reservation.delivery,
        detail=f"provider_status={raw_status}",
    )
    return {
        "matched": True,
        "reservation_id": reservation.pk,
        "delivery": reservation.delivery,
    }


def process_whatsapp_webhook(payload, *, account):
    """Process all inbound messages and status callbacks for a verified webhook."""
    events = parse_webhook_events(payload)
    ingested = []
    replayed = []
    statuses = []

    for msg, metadata in events["messages"]:
        normalized = normalize_whatsapp_message(
            msg, metadata, account_ref=account.account_ref
        )
        inbound, created = intake.persist_inbound(normalized, account=account)
        target = ingested if created else replayed
        target.append(inbound.pk)

    for status_event, _metadata in events["statuses"]:
        statuses.append(apply_status_callback(status_event, account=account))

    return {
        "ingested": ingested,
        "replayed": replayed,
        "statuses": statuses,
    }
