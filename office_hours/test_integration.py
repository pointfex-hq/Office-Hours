"""Integrated portal tests on the API surface (ported to integration v2).

Same behaviors as the original A13 integration round: WhatsApp replay
suppression, approval and dispatch with provider receipts, evidence
replacement holding an approved draft, pause isolation and owner isolation.
"""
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

    def select(self, item):
        response = self.client.post(
            f"/api/inbox/{item.pk}/select",
            data='{"option": "accept", "variables": {}}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["revision"]

    def test_whatsapp_replay_approval_and_status(self):
        for _ in range(2):
            simulate_intake(self.chat, "W-01", "What is the report format?", message_id="synthetic-replay")
        item = self.chat.inbound_messages.get(provider_message_id="synthetic-replay")
        # The route classifier may pre-draft; selection creates the reviewed revision.
        self.assertGreaterEqual(item.drafts.count(), 1)
        self.assertEqual(InboundMessage.objects.filter(provider_message_id="synthetic-replay").count(), 1)

        revision = self.select(item)
        self.assertEqual(
            self.client.post(f"/api/review/{item.pk}/approve",
                             data=f'{{"revision": {revision}}}',
                             content_type="application/json").status_code,
            200,
        )
        for _ in range(2):
            self.client.post(f"/api/dispatch/{item.pk}",
                             data=f'{{"revision": {revision}}}',
                             content_type="application/json")
        receipt = OutboundReservation.objects.get(inbound=item)
        self.assertEqual(receipt.submission_attempts, 1)
        self.assertEqual(receipt.delivery, "accepted")

        whatsapp.apply_status_callback(
            {"id": receipt.outbound_provider_id, "status": "delivered"}, account=self.chat
        )
        feed = self.client.get("/api/inbox").json()
        card = next(entry for entry in feed["items"] if entry["inbound_id"] == item.pk)
        self.assertEqual(card["badge"], "delivered")

    def test_replacing_evidence_holds_an_approved_draft(self):
        item = self.gmail.inbound_messages.get(sender__sender_ref="G-01")
        revision = self.select(item)
        self.client.post(f"/api/review/{item.pk}/approve",
                         data=f'{{"revision": {revision}}}',
                         content_type="application/json")
        saved = self.client.post(
            "/api/sections/save",
            data='{"topic": "format", "title": "Updated format", "body": "Please use DOCX."}',
            content_type="application/json",
        ).json()
        self.client.post(
            f"/api/sections/{saved['id']}/transition",
            data='{"action": "publish"}',
            content_type="application/json",
        )
        self.client.post(f"/api/dispatch/{item.pk}",
                         data=f'{{"revision": {revision}}}',
                         content_type="application/json")
        self.assertEqual(
            OutboundReservation.objects.get(inbound=item).hold_reason, "evidence_superseded"
        )

        fresh = simulate_intake(self.gmail, "G-03", "What file type should I submit?")
        bundle = fresh.draft_bundle
        self.assertIn("DOCX", bundle.accept_text)

    def test_pause_and_owner_isolation(self):
        self.client.post(
            f"/api/connections/{self.gmail.pk}/pause",
            data='{"paused": true}',
            content_type="application/json",
        )
        self.gmail.refresh_from_db()
        self.chat.refresh_from_db()
        self.assertTrue(self.gmail.paused)
        self.assertFalse(self.chat.paused)

        item = self.gmail.inbound_messages.first()
        other = get_user_model().objects.create_user("other")
        from accounts.models import Profile

        profile, _ = Profile.objects.get_or_create(user=other)
        profile.role = Profile.Role.OWNER
        profile.approved = True
        profile.save(update_fields=["role", "approved"])
        self.client.force_login(other)
        self.assertEqual(
            self.client.post(f"/api/review/{item.pk}/dismiss").status_code, 404
        )
        self.assertEqual(self.client.get("/api/inbox").json()["count"], 0)
