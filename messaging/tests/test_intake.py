"""B2 — authenticated intake.

Done when verified — the authenticated callback persists once before
acknowledgment, invalid credentials fail and a replay returns the existing ID.
"""
import json

from django.test import Client, TestCase
from django.urls import reverse

from messaging.models import Channel, Contact, Conversation, InboundMessage, ReplyDraft
from messaging.tests.factories import RAW_TOKEN, make_account, make_draft, make_owner
from messaging.tests.factories import message_payload


class IntakeTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        self.account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.client = Client()
        self.url = reverse("messaging:intake-inbound")

    def post(self, payload, token=RAW_TOKEN):
        headers = {}
        if token is not None:
            headers["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        return self.client.post(
            self.url, data=json.dumps(payload), content_type="application/json", **headers
        )

    def test_valid_callback_persists_before_acknowledgment(self):
        response = self.post(message_payload(self.account))
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertTrue(body["created"])
        self.assertFalse(body["replayed"])
        # The acknowledged ID exists; persistence completed before the reply.
        inbound = InboundMessage.objects.get(pk=body["inbound_id"])
        self.assertEqual(inbound.provider_message_id, "mail-1")
        self.assertEqual(body["conversation_id"], "thread-1")

    def test_invalid_credential_fails_before_persistence(self):
        response = self.post(message_payload(self.account), token="not-the-token")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "invalid_credential")
        self.assertEqual(InboundMessage.objects.count(), 0)
        self.assertEqual(Contact.objects.count(), 0)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_missing_credential_fails(self):
        response = self.post(message_payload(self.account), token=None)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(InboundMessage.objects.count(), 0)

    def test_replay_returns_existing_id_without_second_draft(self):
        first = self.post(message_payload(self.account)).json()
        inbound = InboundMessage.objects.get(pk=first["inbound_id"])
        make_draft(inbound)

        replay = self.post(message_payload(self.account))
        self.assertEqual(replay.status_code, 200)
        body = replay.json()
        self.assertFalse(body["created"])
        self.assertTrue(body["replayed"])
        self.assertEqual(body["inbound_id"], first["inbound_id"])
        self.assertEqual(InboundMessage.objects.count(), 1)
        self.assertEqual(ReplyDraft.objects.filter(inbound=inbound).count(), 1)

    def test_invalid_payload_rejected(self):
        response = self.post({"channel": "gmail"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], "invalid_payload")
        self.assertEqual(InboundMessage.objects.count(), 0)

    def test_malformed_json_rejected(self):
        response = self.client.post(
            self.url,
            data="{not json",
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {RAW_TOKEN}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(InboundMessage.objects.count(), 0)

    def test_disconnected_account_suspends_intake(self):
        self.account.connected = False
        self.account.save(update_fields=["connected"])
        response = self.post(message_payload(self.account))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"], "account_unavailable")
        self.assertEqual(InboundMessage.objects.count(), 0)

    def test_status_callback_never_starts_a_conversation(self):
        payload = message_payload(self.account, event="status")
        response = self.post(payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(InboundMessage.objects.count(), 0)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_whatsapp_replay_does_not_extend_service_window(self):
        chat = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        first = self.post(
            message_payload(chat, conversation_id="chat-7", provider_message_id="chat-42")
        ).json()
        inbound = InboundMessage.objects.get(pk=first["inbound_id"])
        window_after_first = inbound.conversation.service_window_expires_at
        self.assertIsNotNone(window_after_first)

        self.post(
            message_payload(chat, conversation_id="chat-7", provider_message_id="chat-42")
        )
        inbound.conversation.refresh_from_db()
        self.assertEqual(inbound.conversation.service_window_expires_at, window_after_first)
