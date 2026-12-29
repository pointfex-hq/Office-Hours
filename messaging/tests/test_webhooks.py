"""Production-readiness tests for the WhatsApp and Gmail webhooks.

Covers the scripted webhook test list: Meta verification and signature
rejection, inbound message to AI 3-option drafts, replay suppression,
24-hour service window enforcement, Gmail suppression rules and threaded
replies, and the atomic single-send reservation.
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import threading
import time
from email import message_from_bytes
import unittest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase

from messaging.models import Channel, InboundMessage, OutboundReservation
from messaging.services import dispatch
from messaging.tests.factories import RAW_TOKEN, make_account, make_owner

APP_SECRET = "test-app-secret"
VERIFY_TOKEN = "test-verify-token"
GMAIL_SECRET = "test-gmail-secret"


def sign(body: bytes, secret: str = APP_SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return "sha256=" + digest


def whatsapp_message_payload(account_ref, sender="student-1", message_id="wa-1", text="What is the report format?"):
    return {
        "entry": [
            {
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": account_ref},
                            "messages": [
                                {
                                    "from": sender,
                                    "id": message_id,
                                    "timestamp": str(int(time.time())),
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ]
            }
        ]
    }


def normalized_inbound(account_ref, message_id="race-1", sender="student-1",
                        text="What is the report format?"):
    """Intake contract payload for direct service calls."""
    stamp = dt.datetime.now(dt.timezone.utc)
    return {
        "channel": "whatsapp",
        "account_id": account_ref,
        "conversation_id": f"wa:{account_ref}:{sender}",
        "provider_message_id": message_id,
        "sender_id": sender,
        "recipient_ids": [account_ref],
        "received_at": stamp.isoformat(),
        "text": text,
        "flags": [],
    }


def gmail_message_payload(message_id="gm-1", sender="student@example.edu",
                           thread="thread-1", body="What file type should I submit?",
                           extra_headers=None):
    headers = [
        {"name": "From", "value": sender},
        {"name": "To", "value": "instructor@example.edu"},
        {"name": "Subject", "value": "Question about the report"},
        {"name": "Message-ID", "value": "<msg-%s@mail.example>" % message_id},
    ]
    headers.extend(extra_headers or [])
    return {
        "id": message_id,
        "threadId": thread,
        "internalDate": str(int(time.time() * 1000)),
        "headers": headers,
        "snippet": body,
    }


class WhatsAppWebhookTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        self.account = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        self.client = Client()
        self.url = "/api/webhooks/whatsapp"
        self.env = {
            "WHATSAPP_APP_SECRET": APP_SECRET,
            "WHATSAPP_VERIFY_TOKEN": VERIFY_TOKEN,
            "DRY_RUN": "true",
        }

    def post_signed(self, payload, signature=None, raw=None):
        body = raw if raw is not None else json.dumps(payload).encode("utf-8")
        with patch.dict(os.environ, self.env):
            return self.client.post(
                self.url,
                data=body,
                content_type="application/json",
                HTTP_X_HUB_SIGNATURE_256=signature if signature is not None else sign(body),
            )

    def test_meta_verification_challenge(self):
        with patch.dict(os.environ, self.env):
            response = self.client.get(
                self.url,
                {"hub.mode": "subscribe", "hub.verify_token": VERIFY_TOKEN, "hub.challenge": "challenge-123"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode("utf-8"), "challenge-123")

    def test_account_webhook_uses_that_accounts_saved_secrets(self):
        from messaging.crypto import encrypt_text

        self.account.credentials_ciphertext = encrypt_text(json.dumps({
            "access_token": "account-access",
            "app_secret": "account-specific-app-secret",
            "verify_token": "account-specific-verify-token",
        }))
        self.account.connection_status = "connected"
        self.account.save(
            update_fields=["credentials_ciphertext", "connection_status", "updated_at"]
        )
        account_url = f"/api/webhooks/whatsapp/{self.account.account_ref}"
        with patch.dict(os.environ, self.env):
            challenge = self.client.get(account_url, {
                "hub.mode": "subscribe",
                "hub.verify_token": "account-specific-verify-token",
                "hub.challenge": "account-challenge",
            })
            body = json.dumps(whatsapp_message_payload(self.account.account_ref)).encode("utf-8")
            signature = sign(body, secret="account-specific-app-secret")
            response = self.client.post(
                account_url,
                data=body,
                content_type="application/json",
                HTTP_X_HUB_SIGNATURE_256=signature,
            )
        self.assertEqual(challenge.status_code, 200)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(InboundMessage.objects.filter(account=self.account).count(), 1)

    def test_invalid_signature_is_rejected_with_403(self):
        response = self.post_signed(whatsapp_message_payload("demo-chat"), signature="sha256=" + "0" * 64)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(InboundMessage.objects.count(), 0)

    def test_inbound_text_creates_three_option_draft(self):
        response = self.post_signed(whatsapp_message_payload("demo-chat"))
        self.assertEqual(response.status_code, 200)
        inbound = InboundMessage.objects.get(provider_message_id="wa-1")
        bundle = inbound.draft_bundle
        self.assertTrue(bundle.accept_text)
        self.assertTrue(bundle.reject_text)
        self.assertTrue(bundle.neutral_text)
        self.assertIn(bundle.recommended_option, {"accept", "reject", "neutral"})
        self.assertTrue(bundle.reason)
        self.assertEqual(set(bundle.variables_json), {"name", "date", "time", "reason"})

    def test_duplicate_webhook_replay_is_suppressed(self):
        payload = whatsapp_message_payload("demo-chat", message_id="wa-replay")
        first = self.post_signed(payload)
        second = self.post_signed(payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(InboundMessage.objects.filter(provider_message_id="wa-replay").count(), 1)
        self.assertEqual(len(second.json()["ingested"]), 0)
        self.assertEqual(len(second.json()["replayed"]), 1)

    def test_24_hour_service_window_enforced(self):
        self.post_signed(whatsapp_message_payload("demo-chat", message_id="wa-window"))
        inbound = InboundMessage.objects.get(provider_message_id="wa-window")
        conversation = inbound.conversation
        self.assertIsNotNone(conversation.service_window_expires_at)

        # Inside the window: dispatch proceeds (DRY_RUN accepted).
        from ai.drafting import select_option
        from messaging.services import approvals

        bundle = inbound.draft_bundle
        _bundle, draft = select_option(inbound, bundle.recommended_option, actor=self.owner)
        approvals.approve(inbound, draft.revision, actor=self.owner)
        reservation = dispatch.reserve(
            inbound, revision=draft.revision, path="manual", actor=self.owner
        )
        result = dispatch.submit(reservation)
        self.assertIn(result.delivery, ("accepted", "delivered"))

        # Outside the window: free-form replies are blocked.
        conversation.service_window_expires_at = conversation.service_window_expires_at.replace(year=2020)
        conversation.save(update_fields=["service_window_expires_at"])
        InboundMessage.objects.get(provider_message_id="wa-window")
        other = InboundMessage.objects.create(
            channel="whatsapp",
            account=self.account,
            conversation=conversation,
            sender=inbound.sender,
            provider_message_id="wa-window-2",
            received_at=inbound.received_at,
            text="One more question",
        )
        from ai.drafting import generate_bundle

        generate_bundle(other)
        _b, other_draft = select_option(other, other.draft_bundle.recommended_option, actor=self.owner)
        approvals.approve(other, other_draft.revision, actor=self.owner)
        other_reservation = dispatch.reserve(other, revision=other_draft.revision, path="manual", actor=self.owner)
        from messaging.services.dispatch import NotDispatchable

        with self.assertRaises(NotDispatchable) as caught:
            dispatch.submit(other_reservation)
        self.assertEqual(caught.exception.reason, "outside_service_window")
        other_reservation.refresh_from_db()
        self.assertEqual(other_reservation.hold_reason, "outside_service_window")

        feed = self.client.get("/api/inbox").json()  # anonymous -> guarded
        self.assertEqual(feed.get("error"), "unauthorized")


class GmailWebhookTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        self.account = make_account(self.owner, Channel.GMAIL, "instructor@example.edu", token=RAW_TOKEN)
        self.client = Client()
        self.url = "/api/webhooks/gmail"
        self.sync_url = "/api/webhooks/gmail/sync"
        self.env = {"GMAIL_WEBHOOK_SECRET": GMAIL_SECRET, "DRY_RUN": "true"}

    def test_push_requires_and_verifies_shared_secret(self):
        body = json.dumps({"message": {"data": "e30="}}).encode("utf-8")
        with patch.dict(os.environ, self.env):
            denied = self.client.post(self.url, data=body, content_type="application/json")
            self.assertEqual(denied.status_code, 403)
            accepted = self.client.post(
                self.url,
                data=body,
                content_type="application/json",
                HTTP_X_WEBHOOK_SECRET=GMAIL_SECRET,
            )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["status"], "accepted")

    def test_sync_ingests_and_suppresses_bounce_and_self_mail(self):
        payload = {
            "account_id": "instructor@example.edu",
            "messages": [
                gmail_message_payload("gm-ok", sender="student@example.edu"),
                gmail_message_payload("gm-bounce", sender="mailer-daemon@example.edu"),
                gmail_message_payload("gm-self", sender="instructor@example.edu"),
                gmail_message_payload(
                    "gm-list", sender="class-list@example.edu",
                    body="Weekly digest",
                    extra_headers=[{"name": "List-Id", "value": "course.announce.example.edu"}],
                ),
            ],
        }
        response = self.client.post(
            self.sync_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(len(body["ingested"]), 1)
        self.assertEqual(len(body["suppressed"]), 3)
        self.assertTrue(body["drafting"])

    def test_gmail_reply_is_threaded(self):
        payload = {"account_id": "instructor@example.edu", "messages": [gmail_message_payload("gm-thread")]}
        self.client.post(
            self.sync_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        inbound = InboundMessage.objects.get(provider_message_id="gm-thread")
        self.assertEqual(inbound.conversation.provider_conversation_id, "thread-1")
        self.assertEqual(inbound.conversation.thread_ref, "<msg-gm-thread@mail.example>")

        from ai.drafting import select_option
        from messaging.services import approvals

        bundle = inbound.draft_bundle
        _bundle, draft = select_option(inbound, bundle.recommended_option, actor=self.owner)
        approvals.approve(inbound, draft.revision, actor=self.owner)
        reservation = dispatch.reserve(inbound, revision=draft.revision, path="manual", actor=self.owner)
        result = dispatch.submit(reservation)
        self.assertIn(result.delivery, ("accepted", "delivered"))

    def test_gmail_reply_all_ccs_original_other_recipients(self):
        from ai.drafting import generate_bundle, select_option
        from messaging.providers import GmailApiAdapter
        from messaging.services import approvals

        payload = {
            "account_id": "instructor@example.edu",
            "messages": [
                gmail_message_payload(
                    "gm-reply-all",
                    sender="student@example.edu",
                    extra_headers=[{"name": "Cc", "value": "colleague@example.edu"}],
                )
            ],
        }
        response = self.client.post(
            self.sync_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        self.assertEqual(response.status_code, 201)
        inbound = InboundMessage.objects.get(provider_message_id="gm-reply-all")
        self.assertEqual(
            inbound.raw_payload["gmail_reply_all_recipients"],
            ["instructor@example.edu", "colleague@example.edu"],
        )
        bundle, _ = generate_bundle(inbound)
        _bundle, draft = select_option(inbound, bundle.recommended_option, actor=self.owner)
        approval = approvals.approve(inbound, draft.revision, actor=self.owner)
        reservation = dispatch.reserve(
            inbound, revision=draft.revision, path="manual", actor=self.owner, approval=approval
        )
        reservation.reply_all = True
        reservation.save(update_fields=["reply_all"])
        self.account.dry_run = False
        self.account.save(update_fields=["dry_run", "updated_at"])

        with patch.object(GmailApiAdapter, "_access_token", return_value="test-access"), patch(
            "messaging.providers._http_post",
            return_value=(200, '{"id":"gmail-out-1"}'),
        ) as send:
            result = GmailApiAdapter(self.account).send_reply(
                account=self.account,
                conversation=inbound.conversation,
                recipient_ref=inbound.sender.sender_ref,
                text="Thanks for your message.",
                reservation_id=reservation.pk,
            )

        self.assertEqual(result.provider_id, "gmail-out-1")
        raw = send.call_args.kwargs["payload"]["raw"]
        message = message_from_bytes(base64.urlsafe_b64decode(raw))
        self.assertEqual(message["To"], "student@example.edu")
        self.assertEqual(message["Cc"], "colleague@example.edu")

    def test_replayed_message_id_is_deduplicated(self):
        payload = {"account_id": "instructor@example.edu", "messages": [gmail_message_payload("gm-dupe")]}
        for _ in range(3):
            self.client.post(
                self.sync_url,
                data=json.dumps(payload),
                content_type="application/json",
                HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
            )
        self.assertEqual(InboundMessage.objects.filter(provider_message_id="gm-dupe").count(), 1)

    def test_real_api_payload_shape_parses_headers(self):
        """Live Gmail responses nest headers under payload.headers."""
        from messaging.services import gmail as gmail_service

        resource = {
            "id": "gm-real",
            "threadId": "thread-real",
            "internalDate": "1766000000000",
            "snippet": "What file type should I submit?",
            "payload": {
                "headers": [
                    {"name": "From", "value": "instructor@example.edu"},
                    {"name": "To", "value": "student@example.edu"},
                    {"name": "Subject", "value": "Re: report"},
                    {"name": "Message-ID", "value": "<real@mail.example>"},
                ]
            },
        }
        normalized = gmail_service.normalize_gmail_message(
            resource, account_ref="instructor@example.edu"
        )
        self.assertEqual(normalized["sender_id"], "instructor@example.edu")
        self.assertIn("self", normalized["flags"])

    def test_signatures_and_quoted_history_are_stripped(self):
        from messaging.services.gmail import clean_message_body

        body = (
            "What file type should I submit?\n\n"
            "-- \n"
            "Best regards,\n"
            "Md. Example Student\n"
            "ID: 2023100000546 | SEU CSE\n"
            "Sent from my iPhone\n\n"
            "On Mon, Dec 22, 2026 at 9:00 PM Instructor <i@example.edu> wrote:\n"
            "> Use PDF for the report.\n"
        )
        cleaned = clean_message_body(body)
        self.assertIn("What file type should I submit?", cleaned)
        for fragment in ("Md. Example Student", "2023100000546", "Sent from my iPhone",
                         "Use PDF for the report"):
            self.assertNotIn(fragment, cleaned)

    def test_plain_short_message_is_left_intact(self):
        from messaging.services.gmail import clean_message_body

        self.assertEqual(
            clean_message_body("When is the deadline?"), "When is the deadline?"
        )


class SingleSendReservationTests(TransactionTestCase):
    """Concurrent approvals can never double-send (NFR-02)."""

    def setUp(self):
        self.owner = make_owner()
        self.account = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        from ai.drafting import generate_bundle, select_option
        from messaging.services import approvals
        from messaging.services.intake import persist_inbound

        inbound, _created = persist_inbound(
            normalized_inbound("demo-chat", message_id="race-1"), account=self.account
        )
        generate_bundle(inbound)
        _bundle, draft = select_option(inbound, inbound.draft_bundle.recommended_option, actor=self.owner)
        self.inbound = inbound
        self.draft = draft
        self.approval = approvals.approve(inbound, draft.revision, actor=self.owner)

    @unittest.skipUnless(
        connection.vendor == "postgresql", "row-lock arbitration requires PostgreSQL"
    )
    def test_two_simultaneous_approvals_submit_once(self):
        from messaging.adapters import RecordingAdapter

        adapter = RecordingAdapter()
        outcomes = []
        barrier = threading.Barrier(2, timeout=10)
        from django.db import connections

        def attempt(label):
            try:
                barrier.wait()
                reservation = dispatch.reserve(
                    self.inbound,
                    revision=self.draft.revision,
                    path="manual",
                    actor=self.owner,
                    approval=self.approval,
                )
                dispatch.submit(reservation, adapter=adapter)
                outcomes.append((label, "sent"))
            except (dispatch.ReservationConflict, dispatch.NotDispatchable):
                outcomes.append((label, "blocked"))
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=attempt, args=("first",)),
            threading.Thread(target=attempt, args=("second",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        self.assertEqual(sorted(result for _label, result in outcomes), ["blocked", "sent"])
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(
            OutboundReservation.objects.get(inbound=self.inbound).submission_attempts, 1
        )
