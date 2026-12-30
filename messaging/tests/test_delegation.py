"""E1 — per-channel delegation persistence.

Done when verified — new channels start in review with empty allowlists and
pausing or disconnecting one leaves the other available.
"""
from django.test import TestCase

from messaging.adapters import RecordingAdapter
from messaging.models import AllowlistEntry, AuditEvent, Channel, ChannelAccount
from messaging.services import delegation, dispatch
from messaging.tests.factories import (
    approve_latest,
    make_account,
    make_draft,
    make_inbound,
    make_owner,
    publish_knowledge,
)


class DelegationTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")

    def test_new_channel_starts_in_review_with_empty_allowlist(self):
        account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.assertEqual(account.mode, ChannelAccount.Mode.REVIEW)
        self.assertEqual(account.allowlist.count(), 0)
        self.assertFalse(account.paused)
        self.assertTrue(account.connected)
        self.assertEqual(account.policy_version, 1)

    def test_policy_version_bumps_on_every_change(self):
        account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        delegation.set_mode(account, ChannelAccount.Mode.AUTO_SEND, self.owner)
        self.assertEqual(account.policy_version, 2)
        delegation.set_allowlist(account, "sender", ["student-1"], self.owner)
        self.assertEqual(account.policy_version, 3)
        delegation.pause_channel(account, self.owner)
        self.assertEqual(account.policy_version, 4)
        self.assertEqual(AuditEvent.objects.filter(action__startswith="channel.").count(), 4)

    def test_pausing_one_channel_leaves_the_other_available(self):
        gmail = make_account(self.owner, Channel.GMAIL, "demo-mail")
        chat = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        gmail_inbound = make_inbound(gmail)
        chat_inbound = make_inbound(
            chat, conversation_id="chat-7", provider_message_id="chat-42"
        )
        for inbound in (gmail_inbound, chat_inbound):
            make_draft(inbound)
            approve_latest(inbound, self.owner)

        delegation.pause_channel(gmail, self.owner)
        gmail_reservation = dispatch.reserve(
            gmail_inbound, revision=1, path="manual", actor=self.owner
        )
        chat_adapter = RecordingAdapter()
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.submit(gmail_reservation, adapter=RecordingAdapter())
        self.assertEqual(caught.exception.reason, "paused")

        chat_reservation = dispatch.reserve(
            chat_inbound, revision=1, path="manual", actor=self.owner
        )
        result = dispatch.submit(chat_reservation, adapter=chat_adapter)
        self.assertEqual(result.delivery, "accepted")
        self.assertEqual(len(chat_adapter.calls), 1)

    def test_disconnecting_one_channel_leaves_the_other_available(self):
        gmail = make_account(self.owner, Channel.GMAIL, "demo-mail")
        chat = make_account(self.owner, Channel.WHATSAPP, "demo-chat")
        delegation.disconnect_channel(gmail, self.owner)

        self.assertEqual(delegation.dispatch_blockers(gmail), "disconnected")
        self.assertIsNone(delegation.dispatch_blockers(chat))

    def test_auto_send_requires_mode_and_allowlist(self):
        account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.assertFalse(delegation.sender_allowed(account, "student-1"))
        delegation.set_allowlist(account, "sender", ["student-1"], self.owner)
        self.assertFalse(delegation.sender_allowed(account, "student-1"))
        delegation.set_mode(account, ChannelAccount.Mode.AUTO_SEND, self.owner)
        self.assertTrue(delegation.sender_allowed(account, "student-1"))
        self.assertFalse(delegation.sender_allowed(account, "student-2"))

    def test_wildcard_allowlist_opens_autopilot_to_all_senders(self):
        account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        delegation.set_allowlist(account, "sender", ["*"], self.owner)
        delegation.set_allowlist(account, "topic", ["*"], self.owner)
        delegation.set_mode(account, ChannelAccount.Mode.AUTO_SEND, self.owner)
        self.assertTrue(delegation.sender_allowed(account, "anyone@example.edu"))
        self.assertTrue(delegation.topic_allowed(account, "anything"))
        self.assertFalse(delegation.sender_allowed(account, "anyone@example.edu") and
                         delegation.dispatch_blockers(account))

    def test_behavior_allowlist_propagates_to_connections(self):
        import json

        account = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.client.force_login(self.owner)
        from accounts.models import Profile

        profile, _ = Profile.objects.get_or_create(user=self.owner)
        profile.approved = True
        profile.save(update_fields=["approved"])
        response = self.client.post(
            "/api/ai-behavior/save",
            data=json.dumps({"allowlist": {"senders": ["student-1", "*"], "topics": ["format"]}}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        account.refresh_from_db()
        self.assertEqual(
            sorted(e.value for e in account.allowlist.filter(kind="sender")),
            sorted(["student-1", "*"]),
        )
        self.assertEqual([e.value for e in account.allowlist.filter(kind="topic")], ["format"])
