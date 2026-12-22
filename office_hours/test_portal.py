from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .models import Channel, Event, Message, Reservation, Section
from .service import eligible, ingest


def packet(**changes):
    base = dict(channel="gmail", account_id="demo-gmail", conversation_id="example",
                provider_message_id="unique", sender_id="G-01", recipient_ids=["demo-gmail"],
                text="What is the report format?", flags=[], received_at=timezone.now())
    return {**base, **changes}


class PortalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("demo")
        call_command("seed_demo", "demo")
        self.ch = Channel.objects.get(kind="gmail")
        self.item = self.ch.message_set.get(status="review")
        self.client.force_login(self.user)

    def act(self, name, **args):
        return self.client.post("/change/", dict(action=name, channel=self.ch.pk, **args))

    def review(self, name, **args):
        return self.act(name, item=self.item.pk, revision=self.item.revision, **args)

    def test_login_logout_and_scope(self):
        self.assertContains(self.client.get("/"), "Instructor inbox")
        self.client.post("/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.review("approve").status_code, 302)
        self.assertContains(self.client.get("/login/"), "Instructor sign in")
        self.client.force_login(User.objects.create_user("other"))
        empty_inbox = self.client.get("/")
        self.assertContains(empty_inbox, "No messages yet")
        self.assertNotContains(empty_inbox, self.item.body)
        self.assertNotContains(empty_inbox, self.item.draft)
        self.assertEqual(self.review("approve").status_code, 404)

    @override_settings(N8N_SHARED_SECRET="synthetic")
    def test_callback(self):
        def post(data, token="synthetic"):
            return self.client.post("/api/intake/", data, content_type="application/json",
                                    HTTP_AUTHORIZATION="Bearer " + token)
        data = packet(received_at=timezone.now().isoformat())
        self.assertEqual(post(data, "invalid").status_code, 403)
        self.assertEqual(post({}).status_code, 400)
        self.assertEqual(post(dict(data, text="x" * 66000)).status_code, 413)
        first = post(data)
        self.assertEqual(first.status_code, 201)
        for _ in range(10):
            self.assertEqual(first.json()["inbound_id"], post(data).json()["inbound_id"])
        self.assertEqual(self.ch.message_set.filter(provider_id="unique").count(), 1)
        self.act("disconnect", version=1)
        self.assertEqual(post(data).status_code, 400)

    def test_edit_revokes_claim(self):
        self.review("approve")
        self.review("edit", draft="Please submit one PDF.")
        self.assertEqual(Reservation.objects.get().state, "cancelled")
        self.review("approve")
        self.assertEqual(Reservation.objects.get().state, "cancelled")
        self.item.refresh_from_db()
        self.review("approve")
        self.review("simulate_dispatch")
        self.assertEqual(Reservation.objects.get().state, "simulated")
        self.assertEqual(Reservation.objects.get().revision, 2)

    def test_pause(self):
        self.review("approve")
        self.act("pause", version=1)
        self.assertEqual(Reservation.objects.get().state, "cancelled")
        self.assertFalse(Channel.objects.get(kind="whatsapp").paused)

    def test_changed_source(self):
        self.review("approve")
        self.act("save", topic="format", title="New rule", body="Please use DOCX.")
        section = Section.objects.get(state="draft")
        self.act("publish", source=section.pk)
        self.assertEqual(Reservation.objects.get().state, "cancelled")
        item, _ = ingest(self.ch.pk, packet())
        self.assertIn("DOCX", item.draft)
        self.act("retire", source=section.pk)
        held, _ = ingest(self.ch.pk, packet(provider_message_id="later"))
        self.assertFalse(held.draft)

    def test_whatsapp_window(self):
        m = Message.objects.get(channel__kind="whatsapp", status="review")
        self.assertTrue(eligible(m, m.received + timedelta(hours=23, minutes=59)))
        self.assertFalse(eligible(m, m.received + timedelta(hours=24)))

    def test_exception_and_takeover(self):
        item, _ = ingest(self.ch.pk, packet(text="What format? May I submit late?"))
        self.assertFalse(item.draft)
        self.review("takeover")
        item, _ = ingest(self.ch.pk, packet(provider_message_id="again", conversation_id="demo-0"))
        self.assertFalse(item.draft)

    def test_new_inbound_holds_older_approval(self):
        self.review("approve")
        ingest(self.ch.pk, packet(conversation_id=self.item.conversation.external_id,
                                  text="May I submit late?"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.reason, "new_inbound")
        self.assertEqual(Reservation.objects.get().state, "cancelled")
        self.review("simulate_dispatch")
        self.assertEqual(Reservation.objects.get().state, "cancelled")

    def test_expiry(self):
        self.ch.message_set.update(created=timezone.now() - timedelta(days=31))
        Event.objects.update(created=timezone.now() - timedelta(days=91))
        call_command("expire_records")
        self.assertFalse(Event.objects.exists())
        self.assertFalse(self.ch.message_set.exclude(body="").exists())
        self.assertTrue(Message.objects.filter(channel__kind="whatsapp").exclude(body="").exists())


class RaceTests(TransactionTestCase):
    def test_approvals_share_one_claim(self):
        owner = User.objects.create_user("race")
        call_command("seed_demo", "race")
        item = Message.objects.get(channel__kind="gmail", status="review")

        def approve(_):
            try:
                client = Client()
                client.force_login(owner)
                return client.post("/change/", {"channel": item.channel_id, "item": item.pk,
                    "revision": 1, "action": "approve"}).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(approve, range(2))), [302, 302])
        self.assertEqual(Reservation.objects.count(), 1)
