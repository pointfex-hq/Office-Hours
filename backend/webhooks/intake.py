"""Core webhook intake, normalization, deduplication, and routing logic."""
from datetime import datetime, timezone as dt_timezone

from django.db import IntegrityError, transaction
from django.utils import timezone

from credentials.models import GmailCredential, WhatsAppCredential
from messaging.models import (
    AuditLog,
    ChannelType,
    ConversationThread,
    InboundMessage,
)
from .validators import detect_gmail_suppression


@transaction.atomic
def ingest_whatsapp_payload(payload: dict) -> dict:
    """Normalize and persist inbound WhatsApp Business webhook events.

    Returns a summary dict with counts of ingested and duplicate messages.
    """
    ingested_ids = []
    duplicate_ids = []
    unmatched_phones = []

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            metadata = value.get("metadata", {})
            phone_number_id = metadata.get("phone_number_id", "")
            if not phone_number_id:
                continue

            cred = WhatsAppCredential.objects.select_related("user").filter(
                phone_number_id=phone_number_id
            ).first()
            if not cred:
                unmatched_phones.append(phone_number_id)
                continue

            user = cred.user
            for msg in value.get("messages", []):
                provider_msg_id = msg.get("id", "")
                sender = msg.get("from", "")
                if not provider_msg_id or not sender:
                    continue

                ts_raw = msg.get("timestamp")
                if ts_raw:
                    try:
                        received_at = datetime.fromtimestamp(int(ts_raw), tz=dt_timezone.utc)
                    except (ValueError, TypeError):
                        received_at = timezone.now()
                else:
                    received_at = timezone.now()

                body_text = ""
                if msg.get("type") == "text":
                    body_text = msg.get("text", {}).get("body", "")
                elif "text" in msg:
                    body_text = msg["text"].get("body", "")

                thread, _ = ConversationThread.objects.get_or_create(
                    user=user,
                    channel=ChannelType.WHATSAPP,
                    external_thread_id=sender,
                    defaults={
                        "participant_identifier": sender,
                        "last_inbound_at": received_at,
                    },
                )
                if thread.last_inbound_at is None or received_at > thread.last_inbound_at:
                    thread.last_inbound_at = received_at
                    thread.save(update_fields=["last_inbound_at", "updated_at"])

                try:
                    with transaction.atomic():
                        inbound = InboundMessage.objects.create(
                            user=user,
                            thread=thread,
                            channel=ChannelType.WHATSAPP,
                            provider_message_id=provider_msg_id,
                            sender_identifier=sender,
                            recipient_identifier=phone_number_id,
                            body_text=body_text,
                            raw_metadata={"type": msg.get("type", "text")},
                            received_at=received_at,
                        )
                except IntegrityError:
                    duplicate_ids.append(provider_msg_id)
                    AuditLog.objects.create(
                        user=user,
                        action="duplicate_rejected",
                        details={"channel": ChannelType.WHATSAPP, "provider_message_id": provider_msg_id},
                    )
                    continue

                AuditLog.objects.create(
                    user=user,
                    inbound_message=inbound,
                    action="webhook_received",
                    details={"channel": ChannelType.WHATSAPP, "sender": sender},
                )
                ingested_ids.append(str(inbound.id))

    return {
        "ingested": ingested_ids,
        "duplicates": duplicate_ids,
        "unmatched_phone_number_ids": unmatched_phones,
    }


@transaction.atomic
def ingest_gmail_payload(payload: dict) -> dict:
    """Normalize and persist an inbound Gmail event with bounce suppression and thread binding."""
    recipient_email = (payload.get("recipient_email") or "").strip().lower()
    provider_msg_id = (payload.get("message_id") or "").strip()
    thread_id = (payload.get("thread_id") or provider_msg_id).strip()
    sender = (payload.get("sender") or "").strip()
    subject = payload.get("subject") or ""
    body_text = payload.get("body") or ""
    headers = payload.get("headers") or {}

    if not recipient_email or not provider_msg_id or not sender:
        return {"status": "ignored", "reason": "missing_required_fields"}

    cred = GmailCredential.objects.select_related("user").filter(
        email_address=recipient_email
    ).first()
    if not cred:
        return {"status": "unmatched", "recipient_email": recipient_email}

    user = cred.user
    received_at = timezone.now()
    suppression_reason = detect_gmail_suppression(sender, headers)

    thread, _ = ConversationThread.objects.get_or_create(
        user=user,
        channel=ChannelType.GMAIL,
        external_thread_id=thread_id,
        defaults={
            "participant_identifier": sender,
            "subject": subject,
            "last_inbound_at": received_at,
        },
    )
    thread.last_inbound_at = received_at
    thread.save(update_fields=["last_inbound_at", "updated_at"])

    try:
        with transaction.atomic():
            inbound = InboundMessage.objects.create(
                user=user,
                thread=thread,
                channel=ChannelType.GMAIL,
                provider_message_id=provider_msg_id,
                sender_identifier=sender,
                recipient_identifier=recipient_email,
                subject=subject,
                body_text=body_text,
                raw_metadata={"headers_present": list(headers.keys())},
                is_suppressed=suppression_reason is not None,
                suppression_reason=suppression_reason or "",
                received_at=received_at,
            )
    except IntegrityError:
        AuditLog.objects.create(
            user=user,
            action="duplicate_rejected",
            details={"channel": ChannelType.GMAIL, "provider_message_id": provider_msg_id},
        )
        return {"status": "duplicate", "provider_message_id": provider_msg_id}

    AuditLog.objects.create(
        user=user,
        inbound_message=inbound,
        action="bounce_suppressed" if suppression_reason else "webhook_received",
        details={
            "channel": ChannelType.GMAIL,
            "thread_id": thread_id,
            "suppression_reason": suppression_reason,
        },
    )
    return {
        "status": "suppressed" if suppression_reason else "ingested",
        "inbound_message_id": str(inbound.id),
        "thread_id": thread_id,
        "suppression_reason": suppression_reason,
    }
