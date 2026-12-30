"""B5, B6, B7, E6, E10, E13 & F4 (AT-05) — WhatsApp integration and recovery tests."""
from datetime import timedelta
import hashlib
import hmac
import json
import os
from pathlib import Path
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from messaging.adapters import RecordingAdapter
from messaging.models import (
    AuditEvent,
    Channel,
    Conversation,
    InboundMessage,
    OutboundReservation,
)
from messaging.services import delegation, dispatch
from messaging.services.redaction import REDACTED, redact_payload, sanitize_n8n_workflow
from messaging.tests.factories import (
    RAW_TOKEN,
    approve_latest,
    make_account,
    make_draft,
    make_owner,
    message_payload,
    publish_knowledge,
)


def _sign(raw_body, secret="wa-test-secret"):
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _wa_webhook_payload(*, messages=None, statuses=None, phone_number_id="demo-chat"):
    value = {"metadata": {"phone_number_id": phone_number_id}}
    if messages is not None:
        value["messages"] = messages
    if statuses is not None:
        value["statuses"] = statuses
    return {
        "object": "whatsapp_business_account",
        "entry": [{"id": "waba-1", "changes": [{"field": "messages", "value": value}]}],
    }


class WhatsAppWebhookTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.wa_account = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        self.wa_account.connection_status = "connected"
        self.wa_account.save(update_fields=["connection_status", "updated_at"])
        self.gmail_account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.client = Client()
        self.url = reverse("messaging:whatsapp-webhook", kwargs={"account_ref": "demo-chat"})

    def _post_signed(self, payload, secret="wa-test-secret", signature=None):
        raw = json.dumps(payload).encode("utf-8")
        sig = signature if signature is not None else _sign(raw, secret)
        with patch.dict(os.environ, {"WHATSAPP_APP_SECRET": secret}):
            return self.client.post(
                self.url,
                data=raw,
                content_type="application/json",
                HTTP_X_HUB_SIGNATURE_256=sig,
            )

    def test_b5_subscription_challenge_verification(self):
        with patch.dict(os.environ, {"WHATSAPP_VERIFY_TOKEN": "verify-123"}):
            ok = self.client.get(
                self.url,
                {"hub.mode": "subscribe", "hub.verify_token": "verify-123", "hub.challenge": "999"},
            )
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.content.decode(), "999")

            bad = self.client.get(
                self.url,
                {"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "999"},
            )
            self.assertEqual(bad.status_code, 403)

    def test_b5_forged_signature_rejected_before_persistence(self):
        payload = _wa_webhook_payload(
            messages=[
                {
                    "id": "wamid.1",
                    "from": "student-wa-1",
                    "timestamp": "1766289600",
                    "type": "text",
                    "text": {"body": "Hello?"},
                }
            ]
        )
        res = self._post_signed(payload, signature="sha256=deadbeef")
        self.assertEqual(res.status_code, 403)
        self.assertEqual(InboundMessage.objects.count(), 0)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_b6_normalizes_text_and_flags_media_only_for_review(self):
        payload = _wa_webhook_payload(
            messages=[
                {
                    "id": "wamid.text1",
                    "from": "student-wa-1",
                    "timestamp": "1766289600",
                    "type": "text",
                    "text": {"body": "What format should I submit?"},
                },
                {
                    "id": "wamid.img1",
                    "from": "student-wa-1",
                    "timestamp": "1766289660",
                    "type": "image",
                    "image": {"id": "media-1"},
                },
            ]
        )
        res = self._post_signed(payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["ingested"]), 2)

        text_msg = InboundMessage.objects.get(provider_message_id="wamid.text1")
        media_msg = InboundMessage.objects.get(provider_message_id="wamid.img1")
        self.assertEqual(text_msg.conversation.provider_conversation_id, "wa:demo-chat:student-wa-1")
        self.assertEqual(text_msg.flags, [])
        self.assertEqual(media_msg.text, "[image message]")
        self.assertIn("attachment", media_msg.flags)

    def test_b7_replay_both_channels_persists_once_per_channel(self):
        wa_payload = _wa_webhook_payload(
            messages=[
                {
                    "id": "wamid.dup1",
                    "from": "student-wa-1",
                    "timestamp": "1766289600",
                    "type": "text",
                    "text": {"body": "Hi"},
                }
            ]
        )
        r1 = self._post_signed(wa_payload)
        r2 = self._post_signed(wa_payload)
        self.assertEqual(len(r1.json()["ingested"]), 1)
        self.assertEqual(len(r2.json()["replayed"]), 1)
        self.assertEqual(InboundMessage.objects.filter(channel=Channel.WHATSAPP).count(), 1)

        gmail_url = reverse("messaging:intake-inbound")
        gmail_payload = json.dumps(message_payload(self.gmail_account, provider_message_id="gm-dup-1"))
        g1 = self.client.post(
            gmail_url,
            data=gmail_payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        g2 = self.client.post(
            gmail_url,
            data=gmail_payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        self.assertEqual(g1.status_code, 201)
        self.assertEqual(g2.status_code, 200)
        self.assertEqual(InboundMessage.objects.filter(channel=Channel.GMAIL).count(), 1)

    def test_e10_status_callback_updates_receipt_and_never_starts_conversation(self):
        # Status callback for an unknown message does not create a conversation.
        unmatched = _wa_webhook_payload(
            statuses=[{"id": "wamid.out-999", "status": "delivered", "timestamp": "1766289700"}]
        )
        res = self._post_signed(unmatched)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertFalse(res.json()["statuses"][0]["matched"])

        # Now ingest a message, submit with lost ack -> unknown, then reconcile via status callback.
        inbound_res = self._post_signed(
            _wa_webhook_payload(
                messages=[
                    {
                        "id": "wamid.in1",
                        "from": "student-wa-1",
                        "timestamp": str(int(timezone.now().timestamp())),
                        "type": "text",
                        "text": {"body": "Question"},
                    }
                ]
            )
        )
        inbound = InboundMessage.objects.get(pk=inbound_res.json()["ingested"][0])
        make_draft(inbound)
        approval = approve_latest(inbound, self.owner)
        reservation = dispatch.reserve(
            inbound, revision=1, path="manual", actor=self.owner, approval=approval
        )
        # Lost ack -> unknown; no blind resend.
        dispatch.submit(reservation, adapter=RecordingAdapter(fail_times=1))
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.UNKNOWN)

        # Simulate provider evidence found for outbound ID, then status callback delivers.
        reservation.outbound_provider_id = "wamid.out-1"
        reservation.save(update_fields=["outbound_provider_id"])
        cb_res = self._post_signed(
            _wa_webhook_payload(
                statuses=[{"id": "wamid.out-1", "status": "delivered", "timestamp": "1766289750"}]
            )
        )
        self.assertEqual(cb_res.status_code, 200)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.DELIVERED)
        self.assertTrue(
            AuditEvent.objects.filter(
                reservation=reservation, action="dispatch.status_callback"
            ).exists()
        )

    def test_f4_at05_24_hour_service_window_boundaries(self):
        now = timezone.now().replace(microsecond=0)

        def _setup_case(msg_id, received_dt):
            res = self._post_signed(
                _wa_webhook_payload(
                    messages=[
                        {
                            "id": msg_id,
                            "from": f"student-{msg_id}",
                            "timestamp": str(int(received_dt.timestamp())),
                            "type": "text",
                            "text": {"body": "Window check"},
                        }
                    ]
                )
            )
            inbound = InboundMessage.objects.get(pk=res.json()["ingested"][0])
            make_draft(inbound)
            approval = approve_latest(inbound, self.owner)
            return dispatch.reserve(
                inbound, revision=1, path="manual", actor=self.owner, approval=approval
            )

        # 1) Just inside 24h (23h 59m 50s ago) -> allowed
        inside = _setup_case("wamid.inside", now - timedelta(hours=23, minutes=59, seconds=50))
        submitted = dispatch.submit(inside, adapter=RecordingAdapter(provider_id="wamid.ok"))
        self.assertEqual(submitted.delivery, OutboundReservation.Delivery.ACCEPTED)

        # 2) Exactly at 24h cutoff -> held
        at_cutoff = _setup_case("wamid.exact", now - timedelta(hours=24))
        with self.assertRaises(dispatch.NotDispatchable) as caught_exact:
            dispatch.submit(at_cutoff, adapter=RecordingAdapter())
        self.assertEqual(caught_exact.exception.reason, "outside_service_window")

        # 3) Beyond 24h cutoff (24h 01m ago) -> held
        beyond = _setup_case("wamid.beyond", now - timedelta(hours=24, minutes=1))
        with self.assertRaises(dispatch.NotDispatchable) as caught_beyond:
            dispatch.submit(beyond, adapter=RecordingAdapter())
        self.assertEqual(caught_beyond.exception.reason, "outside_service_window")

    def test_e13_redaction_and_sanitized_n8n_workflows(self):
        sample = {
            "Authorization": "Bearer secret-jwt-token",
            "from": "+15551234567",
            "text": "Private student message",
            "nested": {"access_token": "tok-123", "note": "Call +1 555 987 6543"},
        }
        redacted = redact_payload(sample)
        self.assertEqual(redacted["Authorization"], REDACTED)
        self.assertEqual(redacted["from"], REDACTED)
        self.assertEqual(redacted["text"], REDACTED)
        self.assertEqual(redacted["nested"]["access_token"], REDACTED)
        self.assertNotIn("555 987 6543", redacted["nested"]["note"])

        n8n_dir = Path(__file__).resolve().parents[2] / "integrations" / "n8n"
        for wf_path in n8n_dir.glob("*.json"):
            data = json.loads(wf_path.read_text(encoding="utf-8"))
            self.assertNotIn("pinData", data)
            self.assertTrue(data.get("meta", {}).get("sanitized"))
            sanitized = sanitize_n8n_workflow(data)
            self.assertEqual(sanitized["name"], data["name"])
