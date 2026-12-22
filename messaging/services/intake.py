"""Authenticated intake for normalized channel events (B2).

Guarantees:
- Authentication and validation happen before any persistence. An invalid
  integration credential fails without writing a row.
- A message is persisted exactly once before the callback is acknowledged.
  A replay returns the existing internal inbound ID and creates no second
  draft or conversation.
"""
from datetime import timezone as datetime_timezone

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from messaging.models import ChannelAccount, Contact, Conversation, InboundMessage

WHATSAPP_SERVICE_WINDOW_HOURS = 24


class IntakeError(Exception):
    """Base class for intake rejections with a stable machine code."""

    status = 400
    code = "invalid_request"

    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


class AuthenticationError(IntakeError):
    status = 401
    code = "invalid_credential"


class AccountUnavailableError(IntakeError):
    status = 409
    code = "account_unavailable"


class PayloadError(IntakeError):
    status = 400
    code = "invalid_payload"


REQUIRED_FIELDS = (
    "channel",
    "account_id",
    "conversation_id",
    "provider_message_id",
    "sender_id",
    "received_at",
    "text",
)


def authenticate_account(channel, account_ref, raw_token):
    """Return the account for a valid token, or raise before persistence."""
    if not raw_token:
        raise AuthenticationError("Missing integration credential")
    accounts = ChannelAccount.objects.filter(channel=channel, account_ref=account_ref)
    for account in accounts:
        # Constant-time comparison against the stored digest.
        if account.verify_integration_token(raw_token):
            if not account.connected:
                raise AccountUnavailableError("Channel account is disconnected")
            return account
    raise AuthenticationError("Invalid integration credential")


def _parse_received_at(raw):
    parsed = parse_datetime(str(raw)) if raw else None
    if parsed is None:
        raise PayloadError("received_at must be an ISO 8601 timestamp")
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, datetime_timezone.utc)
    return parsed


def validate_payload(payload):
    if not isinstance(payload, dict):
        raise PayloadError("A single message object is required")
    missing = [name for name in REQUIRED_FIELDS if payload.get(name) in (None, "")]
    if missing:
        raise PayloadError("Missing fields: " + ", ".join(missing))
    if not isinstance(payload.get("recipient_ids", []), list):
        raise PayloadError("recipient_ids must be a list")
    if not isinstance(payload.get("flags", []), list):
        raise PayloadError("flags must be a list")
    return payload


def persist_inbound(payload, *, account):
    """Persist one normalized inbound message exactly once.

    Returns ``(inbound, created)``. A replay resolves to the existing row.
    """
    validate_payload(payload)
    received_at = _parse_received_at(payload["received_at"])
    sender_ref = str(payload["sender_id"])
    conversation_ref = str(payload["conversation_id"])
    provider_message_id = str(payload["provider_message_id"])

    try:
        with transaction.atomic():
            account = ChannelAccount.objects.select_for_update().get(pk=account.pk)
            if not account.connected:
                raise AccountUnavailableError("Channel account is disconnected")
            contact, _ = Contact.objects.get_or_create(
                account=account, sender_ref=sender_ref
            )
            conversation, _ = Conversation.objects.get_or_create(
                account=account,
                provider_conversation_id=conversation_ref,
                defaults={"contact": contact},
            )
            window_expiry = None
            if account.channel == "whatsapp":
                window_expiry = received_at + timezone.timedelta(
                    hours=WHATSAPP_SERVICE_WINDOW_HOURS
                )
            if conversation.last_inbound_at is None or received_at >= conversation.last_inbound_at:
                Conversation.objects.filter(pk=conversation.pk).update(
                    last_inbound_at=received_at,
                    service_window_expires_at=window_expiry,
                )
            inbound = InboundMessage.objects.create(
                channel=account.channel,
                account=account,
                conversation=conversation,
                sender=contact,
                provider_message_id=provider_message_id,
                recipient_refs=list(payload.get("recipient_ids", [])),
                received_at=received_at,
                text=str(payload["text"]),
                flags=list(payload.get("flags", [])),
            )
            from office_hours.knowledge import prepare_draft

            prepare_draft(inbound)
            return inbound, True
    except IntegrityError:
        # Replay: the unique channel/account/provider ID constraint fired.
        existing = InboundMessage.objects.get(
            channel=account.channel,
            account=account,
            provider_message_id=provider_message_id,
        )
        return existing, False


def intake(payload, raw_token):
    """Authenticate, validate and persist before acknowledging."""
    payload = validate_payload(payload)
    account = authenticate_account(
        payload["channel"], payload["account_id"], raw_token
    )
    if payload.get("event") == "status":
        # Provider status callbacks update receipts and never start work.
        raise PayloadError("Status callbacks must call the receipt endpoint")
    inbound, created = persist_inbound(payload, account=account)
    return inbound, created
