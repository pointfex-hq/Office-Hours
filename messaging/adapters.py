"""Channel adapters used to submit approved replies through n8n.

The application never holds provider credentials. n8n owns the Gmail and
WhatsApp workflows and their secrets; Django calls one authenticated
dispatch endpoint per channel workflow.
"""
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


class TransportError(Exception):
    """The outcome of a submission is unknown (timeout, connection loss)."""


@dataclass
class AdapterResult:
    outcome: str  # "accepted" | "failed" | "delivered"
    provider_id: str = ""


class RecordingAdapter:
    """Test adapter that records calls and returns a scripted outcome."""

    def __init__(self, outcome="accepted", provider_id="prov-1", fail_times=0):
        self.outcome = outcome
        self.provider_id = provider_id
        self.fail_times = fail_times
        self.calls = []

    def send_reply(self, *, account, conversation, recipient_ref, text, reservation_id):
        self.calls.append(
            {
                "channel": account.channel,
                "account_ref": account.account_ref,
                "conversation": conversation.provider_conversation_id,
                "recipient_ref": recipient_ref,
                "text": text,
                "reservation_id": reservation_id,
            }
        )
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TransportError("simulated lost acknowledgment")
        return AdapterResult(outcome=self.outcome, provider_id=self.provider_id)


class N8nAdapter:
    """Submits a reply through the persistent n8n dispatch workflow."""

    def __init__(self, base_url=None, token=None, timeout=10):
        self.base_url = (base_url or os.getenv("N8N_DISPATCH_URL", "")).rstrip("/")
        self.token = token if token is not None else os.getenv("N8N_DISPATCH_TOKEN", "")
        self.timeout = timeout

    def send_reply(self, *, account, conversation, recipient_ref, text, reservation_id):
        if not self.base_url:
            raise TransportError("N8N_DISPATCH_URL is not configured")
        from messaging.models import OutboundReservation

        reservation = OutboundReservation.objects.filter(pk=reservation_id).select_related(
            "inbound"
        ).first()
        reply_all_recipients = []
        if reservation and reservation.reply_all:
            excluded = {
                str(account.account_ref or "").strip().casefold(),
                str(recipient_ref or "").strip().casefold(),
            }
            seen = set(excluded)
            for address in (reservation.inbound.raw_payload or {}).get(
                "gmail_reply_all_recipients", []
            ):
                address = str(address).strip()
                if address and address.casefold() not in seen:
                    seen.add(address.casefold())
                    reply_all_recipients.append(address)
        payload = json.dumps(
            {
                "channel": account.channel,
                "account_ref": account.account_ref,
                "conversation_id": conversation.provider_conversation_id,
                "recipient_id": recipient_ref,
                "reply_all": bool(reservation and reservation.reply_all),
                "reply_all_recipients": reply_all_recipients,
                "text": text,
                "reservation_id": reservation_id,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.base_url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "office-hours-dispatch",
            },
        )
        if self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
                provider_id = ""
                try:
                    provider_id = str(json.loads(body).get("outbound_id") or "")
                except (ValueError, AttributeError):
                    provider_id = ""
                return AdapterResult(outcome="accepted", provider_id=provider_id)
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                return AdapterResult(outcome="failed", provider_id="")
            raise TransportError(f"dispatch endpoint returned {error.code}")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TransportError("dispatch outcome unknown") from None
