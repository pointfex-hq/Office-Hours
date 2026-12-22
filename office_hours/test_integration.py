from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from messaging.models import InboundMessage, OutboundReservation
from messaging.services import whatsapp

from .views import simulate_intake


class IntegratedPortalTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("demo")
        call_command("seed_demo", self.owner.username)
        self.client.force_login(self.owner)
        self.gmail = self.owner.channel_accounts.get(channel="gmail")
        self.chat = self.owner.channel_accounts.get(channel="whatsapp")

    def action(self, name, account, item=None, **fields):
        payload = {"action": name, "channel": account.pk, **fields}
        if item:
            draft = item.drafts.first()
            payload.update(item=item.pk, revision=draft.revision if draft else 0)
        return self.client.post("/change/", payload)

    def test_whatsapp_replay_approval_and_status(self):
        for _ in range(2):
            simulate_intake(self.chat, "W-01", "What is the report format?", message_id="synthetic-replay")
        item = self.chat.inbound_messages.get(provider_message_id="synthetic-replay")
        self.assertEqual(item.drafts.count(), 1)
        self.assertEqual(self.action("approve", self.chat, item).status_code, 302)
        for _ in range(2):
            self.action("simulate_dispatch", self.chat, item)
        receipt = OutboundReservation.objects.get(inbound=item)
        self.assertEqual(receipt.submission_attempts, 1)
        self.assertEqual(receipt.delivery, "accepted")
        whatsapp.apply_status_callback({"id": receipt.outbound_provider_id, "status": "delivered"}, account=self.chat)
        self.assertContains(self.client.get("/"), "delivered (simulated)")

    def test_replacing_evidence_holds_an_approved_draft(self):
        item = self.gmail.inbound_messages.filter(drafts__isnull=False).get()
        self.action("approve", self.gmail, item)
        self.action("save", self.gmail, topic="format", title="Updated format", body="Please use DOCX.")
        self.action("publish", self.gmail, source=self.owner.section_set.get(state="draft").pk)
        self.action("simulate_dispatch", self.gmail, item)
        self.assertEqual(OutboundReservation.objects.get(inbound=item).hold_reason, "evidence_superseded")
        inbound, _ = simulate_intake(self.gmail, "G-01", "What is the report format?")
        self.assertIn("DOCX", inbound.drafts.get().body)

    def test_pause_and_owner_isolation(self):
        self.action("pause", self.gmail, version=self.gmail.policy_version)
        self.gmail.refresh_from_db()
        self.chat.refresh_from_db()
        self.assertTrue(self.gmail.paused)
        self.assertFalse(self.chat.paused)
        item = self.gmail.inbound_messages.first()
        self.client.force_login(get_user_model().objects.create_user("other"))
        self.assertEqual(self.action("takeover", self.gmail, item).status_code, 404)
        self.assertEqual(self.client.post(f"/api/review/{item.pk}/dismiss").status_code, 404)
        self.assertEqual(InboundMessage.objects.count(), 4)
