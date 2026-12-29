"""Outbound channel adapters for WhatsApp Cloud and Gmail, with DRY_RUN.

Both adapters submit through the provider APIs when live credentials are
configured. With ``DRY_RUN=true`` (the default) nothing leaves the machine:
the submission is recorded with a synthetic provider ID so local runs,
demos and tests are always safe. Message bodies and credentials are never
written to logs.
"""
import base64
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from messaging.adapters import AdapterResult, TransportError
from messaging.crypto import CryptoError, decrypt_text

GRAPH_BASE = "https://graph.facebook.com/v20.0"
GMAIL_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def dry_run_enabled(account=None):
    if account is not None and account.dry_run is not None:
        return account.dry_run
    return os.getenv("DRY_RUN", "true").strip().lower() not in ("false", "0", "no")


def _credentials(account):
    try:
        raw = decrypt_text(account.credentials_ciphertext)
    except CryptoError:
        return {}
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _http_post(url, *, payload, headers, timeout=15, encoding="json"):
    if encoding == "form":
        data = urllib.parse.urlencode(payload).encode("utf-8")
    else:
        data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TransportError("provider unreachable") from None


def _http_get(url, *, headers, timeout=15):
    request = urllib.request.Request(url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TransportError("provider unreachable") from None


def test_connection(account):
    """Verify saved credentials with the provider without sending a message."""
    credentials = _credentials(account)
    if account.channel == "whatsapp":
        access_token = credentials.get("access_token", "")
        if not access_token:
            raise TransportError("WhatsApp access token is not configured")
        account_ref = urllib.parse.quote(str(account.account_ref), safe="")
        status, _body = _http_get(
            f"{GRAPH_BASE}/{account_ref}?fields=id",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if not 200 <= status < 300:
            raise TransportError(f"whatsapp credential check returned {status}")
        return

    adapter = GmailApiAdapter(account)
    access_token = adapter._access_token()
    if not access_token:
        raise TransportError("Gmail token exchange returned no token")


class WhatsAppGraphAdapter:
    """Submit replies through the Meta WhatsApp Business Cloud API."""

    channel = "whatsapp"

    def __init__(self, account):
        self.account = account
        self.credentials = _credentials(account)

    def send_reply(self, *, account, conversation, recipient_ref, text, reservation_id):
        if dry_run_enabled(account):
            return AdapterResult(
                outcome="accepted", provider_id=f"dryrun-wa-{secrets.token_hex(8)}"
            )
        access_token = self.credentials.get("access_token", "")
        if not access_token:
            raise TransportError("WhatsApp access token is not configured")
        status, _body = _http_post(
            f"{GRAPH_BASE}/{account.account_ref}/messages",
            payload={
                "messaging_product": "whatsapp",
                "to": recipient_ref,
                "type": "text",
                "text": {"body": text},
            },
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
        )
        if 200 <= status < 300:
            return AdapterResult(outcome="accepted", provider_id=f"wa-{secrets.token_hex(8)}")
        if 400 <= status < 500:
            return AdapterResult(outcome="failed", provider_id="")
        raise TransportError(f"whatsapp graph returned {status}")


class GmailApiAdapter:
    """Submit threaded replies through the Gmail API.

    Replies carry ``In-Reply-To`` and ``References`` so they land in the exact
    original thread, per the Gmail threading contract.
    """

    channel = "gmail"

    def __init__(self, account):
        self.account = account
        self.credentials = _credentials(account)

    def _access_token(self):
        client_id = self.credentials.get("client_id", "")
        client_secret = self.credentials.get("client_secret", "")
        refresh_token = self.credentials.get("refresh_token", "")
        if not (client_id and client_secret and refresh_token):
            raise TransportError("Gmail OAuth credentials are not configured")
        payload = {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        status, body = _http_post(
            GMAIL_TOKEN_URL,
            payload=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            encoding="form",
        )
        if not (200 <= status < 300):
            raise TransportError(f"gmail token exchange returned {status}")
        try:
            return json.loads(body).get("access_token", "")
        except ValueError:
            raise TransportError("gmail token exchange returned no token") from None

    def send_reply(self, *, account, conversation, recipient_ref, text, reservation_id):
        if dry_run_enabled(account):
            return AdapterResult(
                outcome="accepted", provider_id=f"dryrun-gm-{secrets.token_hex(8)}"
            )
        access_token = self._access_token()
        message = EmailMessage()
        message["To"] = recipient_ref
        message["From"] = (
            self.credentials.get("authorized_email") or account.account_ref or "me"
        )
        message["Subject"] = f"Re: {conversation.provider_conversation_id}"
        message["Date"] = formatdate(localtime=False)
        message["Message-ID"] = make_msgid()
        from messaging.models import OutboundReservation

        reservation = OutboundReservation.objects.filter(pk=reservation_id).select_related(
            "inbound"
        ).first()
        if reservation and reservation.reply_all:
            own_address = str(account.account_ref or "").strip().casefold()
            sender_address = str(recipient_ref or "").strip().casefold()
            cc_recipients = []
            seen = {own_address, sender_address}
            for address in (reservation.inbound.raw_payload or {}).get(
                "gmail_reply_all_recipients", []
            ):
                address = str(address).strip()
                if address and address.casefold() not in seen:
                    seen.add(address.casefold())
                    cc_recipients.append(address)
            if cc_recipients:
                message["Cc"] = ", ".join(cc_recipients)
        thread_ref = getattr(conversation, "thread_ref", "") or ""
        payload = {"raw": ""}
        if thread_ref:
            # Only threads that came from a real Gmail message carry a valid
            # thread id and references; synthetic conversations send a fresh
            # message instead of guessing an invalid thread.
            message["In-Reply-To"] = thread_ref
            message["References"] = thread_ref
        message.set_content(text)
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        payload = {"raw": raw}
        if thread_ref:
            payload["threadId"] = conversation.provider_conversation_id
        status, body = _http_post(
            GMAIL_SEND_URL,
            payload=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
        )
        if 200 <= status < 300:
            provider_id = ""
            try:
                provider_id = str(json.loads(body).get("id") or "")
            except (ValueError, AttributeError):
                provider_id = ""
            return AdapterResult(
                outcome="accepted", provider_id=provider_id or f"gm-{secrets.token_hex(8)}"
            )
        if 400 <= status < 500:
            return AdapterResult(outcome="failed", provider_id="")
        raise TransportError(f"gmail send returned {status}")


def build_adapter(account):
    """Return the outbound adapter for a channel account."""
    if account.channel == "whatsapp":
        return WhatsAppGraphAdapter(account)
    return GmailApiAdapter(account)
