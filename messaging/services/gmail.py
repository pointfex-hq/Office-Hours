"""Gmail inbound intake: Pub/Sub pushes, manual sync and suppression rules.

Implements the Gmail half of WBS B3/B4 against the shared intake contract:
- Accept Gmail Pub/Sub push notifications and polled message resources.
- Suppress self-mail, mailing lists, bounces and automated replies.
- Deduplicate by Gmail message ID (replays return the existing inbound ID).
- Preserve the original ``threadId`` and ``Message-ID`` so outbound replies
  thread correctly with ``In-Reply-To`` and ``References`` headers.
"""
import base64
import json
import re
from email.utils import getaddresses

from django.db import transaction

from messaging.models import Channel
from messaging.services import intake


class GmailWebhookError(Exception):
    status = 400
    code = "invalid_gmail_payload"

    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


AUTOMATED_HEADERS = ("auto-submitted", "x-auto-response-suppress", "x-autoreply")
LIST_HEADERS = ("list-id", "list-unsubscribe", "precedence")
BOUNCE_SENDERS = ("mailer-daemon", "postmaster", "noreply", "no-reply")

QUOTE_PATTERNS = (
    re.compile(r"^\s*On .{10,120} wrote:\s*$", re.MULTILINE),          # Gmail quote header
    re.compile(r"^\s*\d{4}-\d{2}-\d{2} .{1,60} wrote:\s*$", re.MULTILINE),
    re.compile(r"^\s*_{5,}\s*$", re.MULTILINE),                        # Outlook divider
    re.compile(r"^\s*From:\s.+\n(?:[ \t].*\n)*?Sent:\s", re.MULTILINE),  # Outlook header block
)
SIGNATURE_DELIMITER = re.compile(r"^\s*--\s*$", re.MULTILINE)
SIGNATURE_NOISE = (
    re.compile(r"^\s*Sent from my .+$", re.MULTILINE | re.IGNORECASE),
    re.compile(r"^\s*Get Outlook for .+$", re.MULTILINE | re.IGNORECASE),
    re.compile(r"^\s*Sent from Yahoo Mail .+$", re.MULTILINE | re.IGNORECASE),
)


def clean_message_body(text):
    """Strip signatures, quoted history and client footers from a message.

    The assistant must reason over what the correspondent actually wrote,
    not their signature block or the quoted thread below it.
    """
    cleaned = str(text or "").replace("\r\n", "\n")
    cut = len(cleaned)
    for pattern in QUOTE_PATTERNS:
        match = pattern.search(cleaned)
        if match:
            cut = min(cut, match.start())
    delimiter = SIGNATURE_DELIMITER.search(cleaned)
    if delimiter and delimiter.start() > 0:
        cut = min(cut, delimiter.start())
    cleaned = cleaned[:cut]
    for pattern in SIGNATURE_NOISE:
        cleaned = pattern.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned or str(text or "").strip()


def _decode_pubsub(payload):
    """Decode a Gmail Pub/Sub push envelope into its inner message."""
    if not isinstance(payload, dict):
        raise GmailWebhookError("Push body must be a JSON object")
    message = payload.get("message") or {}
    data = message.get("data") if isinstance(message, dict) else None
    if not data:
        # Some test harnesses send the inner envelope directly.
        if payload.get("emailAddress") or payload.get("historyId"):
            return {"emailAddress": payload.get("emailAddress", ""),
                    "historyId": payload.get("historyId", "")}
        raise GmailWebhookError("Push body must include message.data")
    try:
        decoded = base64.urlsafe_b64decode(str(data)).decode("utf-8")
        inner = json.loads(decoded)
    except (ValueError, TypeError) as error:
        raise GmailWebhookError("message.data is not valid base64 JSON") from error
    return inner


def parse_pubsub_push(payload):
    """Normalize a Gmail Pub/Sub push to ``{email_address, history_id}``."""
    inner = _decode_pubsub(payload)
    return {
        "email_address": str(inner.get("emailAddress") or ""),
        "history_id": str(inner.get("historyId") or ""),
    }


def suppression_flags(headers, *, account_ref, sender):
    """Return adapter flags for suppressed or held mail (B4)."""
    flags = []
    normalized = {(key.lower() or ""): str(value) for key, value in (headers or {}).items()}
    sender_lower = str(sender or "").strip().lower()
    if sender_lower and sender_lower.split("@", 1)[0] == str(account_ref).split("@", 1)[0].lower():
        flags.append("self")
    if any(bounce in sender_lower for bounce in BOUNCE_SENDERS):
        flags.append("bounce")
    if any(header in normalized for header in LIST_HEADERS):
        flags.append("mailing_list")
    if any(header in normalized for header in AUTOMATED_HEADERS):
        flags.append("automated")
    subject = normalized.get("subject", "")
    if re.search(
        r"\b(out of (the )?office|automatic reply|undeliverable)\b", subject, re.IGNORECASE
    ):
        flags.append("automated")
    return flags


def normalize_gmail_message(message, *, account_ref):
    """Map one Gmail API message resource to the /api/intake/inbound contract."""
    if not isinstance(message, dict):
        raise GmailWebhookError("Message must be a JSON object")
    provider_message_id = str(message.get("id") or "").strip()
    thread_id = str(message.get("threadId") or provider_message_id).strip()
    if not provider_message_id:
        raise GmailWebhookError("Message requires a Gmail message ID")

    headers = message.get("headers") or (message.get("payload") or {}).get("headers") or {}
    if isinstance(headers, list):
        headers = {
            str(item.get("name", "")): str(item.get("value", ""))
            for item in headers
            if isinstance(item, dict)
        }
    header_map = {str(k).lower(): str(v) for k, v in (headers or {}).items()}

    sender = _email_of(header_map.get("from", ""))
    recipient = _email_of(header_map.get("to", "")) or str(account_ref)
    reply_all_recipients = []
    for header_name in ("to", "cc"):
        reply_all_recipients.extend(
            address.strip()
            for _display_name, address in getaddresses([header_map.get(header_name, "")])
            if address.strip()
        )
    # Preserve order while removing repeated addresses case-insensitively.
    unique_recipients = []
    seen_recipients = set()
    for address in reply_all_recipients:
        key = address.casefold()
        if key not in seen_recipients:
            seen_recipients.add(key)
            unique_recipients.append(address)
    reply_all_recipients = unique_recipients
    body = clean_message_body(
        str(message.get("snippet") or message.get("body") or "")
    ) or "[no body]"
    internal_date = message.get("internalDate") or message.get("received_at")
    received_at = _iso(internal_date)
    message_id_ref = header_map.get("message-id", "")

    flags = suppression_flags(header_map, account_ref=account_ref, sender=sender)
    if message.get("labelIds") and "DRAFT" in (message.get("labelIds") or []):
        flags.append("automated")

    return {
        "channel": Channel.GMAIL,
        "account_id": str(account_ref),
        "conversation_id": thread_id,
        "provider_message_id": provider_message_id,
        "sender_id": sender or "unknown-sender",
        "recipient_ids": [recipient],
        "received_at": received_at,
        "text": body,
        "flags": flags,
        "thread_ref": message_id_ref,
        "reply_all_recipients": reply_all_recipients,
    }


def _email_of(raw):
    match = re.search(r"<([^>]+)>", str(raw or ""))
    if match:
        return match.group(1).strip()
    return str(raw or "").strip()


def _iso(raw):
    if raw is None:
        raise GmailWebhookError("Message requires a timestamp")
    try:
        value = float(str(raw))
    except (TypeError, ValueError):
        return str(raw)
    from datetime import datetime, timezone

    return datetime.fromtimestamp(value / (1000 if value > 10_000_000_000 else 1), tz=timezone.utc).isoformat()


@transaction.atomic
def ingest_gmail_message(message, *, account):
    """Persist one Gmail message exactly once before acknowledging."""
    normalized = normalize_gmail_message(message, account_ref=account.account_ref)
    thread_ref = normalized.pop("thread_ref", "")
    reply_all_recipients = normalized.pop("reply_all_recipients", [])
    inbound, created = intake.persist_inbound(normalized, account=account)
    if thread_ref:
        inbound.conversation.thread_ref = thread_ref
        inbound.conversation.save(update_fields=["thread_ref"])
    if reply_all_recipients:
        inbound.raw_payload = {
            **(inbound.raw_payload or {}),
            "gmail_reply_all_recipients": reply_all_recipients,
        }
        inbound.save(update_fields=["raw_payload"])
    return inbound, created
