"""E8 — recheck state before dispatch.

Done when verified — the service revalidates sender/topic, active channel,
pause, current conversation and evidence. New inbound or a prior manual
response holds stale work.
"""
from django.test import TestCase
from django.utils import timezone

from messaging.adapters import RecordingAdapter
from messaging.models import AuditEvent, OutboundReservation
from messaging.services import delegation, dispatch
from messaging.tests.factories import (
    approve_latest,
    make_account,
    make_draft,
    make_inbound,
    make_owner,
    message_payload,
    publish_knowledge,
)
from messaging.services.intake import persist_inbound


class PrecheckTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)
        self.draft = make_draft(self.inbound)
        self.approval = approve_latest(self.inbound, self.owner)
        self.reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner, approval=self.approval
        )

    def submit_expecting(self, reason, adapter=None):
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.submit(self.reservation, adapter=adapter or RecordingAdapter())
        self.assertEqual(caught.exception.reason, reason)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.hold_reason, reason)
        self.assertEqual(
            AuditEvent.objects.filter(
                reservation=self.reservation, action="dispatch.hold"
            ).count(),
            1,
        )

    def test_happy_path_dispatches(self):
        adapter = RecordingAdapter(provider_id="prov-7")
        result = dispatch.submit(self.reservation, adapter=adapter)
        self.assertEqual(result.delivery, OutboundReservation.Delivery.ACCEPTED)
        self.assertEqual(result.outbound_provider_id, "prov-7")
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(self.reservation.hold_reason, "")

    def test_pause_holds_queued_work(self):
        delegation.pause_channel(self.account, self.owner)
        self.submit_expecting("paused")

    def test_disconnect_holds_queued_work(self):
        delegation.disconnect_channel(self.account, self.owner)
        self.submit_expecting("disconnected")

    def test_new_inbound_holds_stale_work(self):
        persist_inbound(
            message_payload(
                self.account, provider_message_id="mail-2", received_at="2026-12-21T05:00:00Z"
            ),
            account=self.account,
        )
        self.submit_expecting("new_inbound")

    def test_prior_manual_response_holds_stale_work(self):
        self.inbound.conversation.manual_response_at = (
            timezone.now() + timezone.timedelta(seconds=1)
        )
        self.inbound.conversation.save(update_fields=["manual_response_at"])
        self.submit_expecting("manual_response")

    def test_superseded_evidence_holds_queued_work(self):
        publish_knowledge(self.owner, "v2")
        self.submit_expecting("evidence_superseded")

    def test_manual_path_requires_a_live_approval(self):
        self.reservation.approval = None
        self.reservation.save(update_fields=["approval"])
        approve_latest(self.inbound, self.owner)
        make_draft(self.inbound, body="Edited after approval.")
        self.submit_expecting("stale_approval")

    def test_automatic_path_rechecks_mode(self):
        inbound = make_inbound(self.account, provider_message_id="mail-3")
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        self.submit_expecting_on(reservation, "review_mode")

    def test_automatic_path_rechecks_global_autopilot_kill_switch(self):
        from accounts.models import SystemSettings

        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        delegation.set_allowlist(self.account, "topic", ["format"], self.owner)
        inbound = make_inbound(self.account, provider_message_id="mail-master-off")
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        settings = SystemSettings.get()
        settings.autopilot_master_enabled = False
        settings.save(update_fields=["autopilot_master_enabled", "updated_at"])

        self.submit_expecting_on(reservation, "master_disabled")

    def test_automatic_path_rechecks_sender_allowlist(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        inbound = make_inbound(self.account, provider_message_id="mail-4")
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        self.submit_expecting_on(reservation, "sender_not_allowed")

    def test_automatic_path_rechecks_always_review_exceptions(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(
            self.account, provider_message_id="mail-5", flags=["extension_request"]
        )
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        self.submit_expecting_on(reservation, "always_review_exception")

    def test_automatic_path_rechecks_policy_version(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(self.account, provider_message_id="mail-6")
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        delegation.resume_channel(self.account, self.owner)  # any later policy change
        self.submit_expecting_on(reservation, "policy_changed")

    def test_automatic_path_rechecks_topic_allowlist(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(
            self.account, provider_message_id="mail-7", flags=["topic:grading"]
        )
        make_draft(inbound)
        reservation = dispatch.reserve(inbound, revision=1, path="automatic")
        self.submit_expecting_on(reservation, "topic_not_allowed")

    def test_recipient_mismatch_holds(self):
        self.reservation.recipient = "someone-else"
        self.reservation.save(update_fields=["recipient"])
        self.submit_expecting("recipient_mismatch")

    def test_whatsapp_service_window_is_enforced(self):
        chat = make_account(self.owner, "whatsapp", "demo-chat")
        inbound = make_inbound(chat, conversation_id="chat-7", provider_message_id="chat-1")
        make_draft(inbound)
        approve_latest(inbound, self.owner)
        inbound.conversation.service_window_expires_at = timezone.now() - timezone.timedelta(
            minutes=1
        )
        inbound.conversation.save(update_fields=["service_window_expires_at"])
        reservation = dispatch.reserve(inbound, revision=1, path="manual", actor=self.owner)
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.submit(reservation, adapter=RecordingAdapter())
        self.assertEqual(caught.exception.reason, "outside_service_window")

    def submit_expecting_on(self, reservation, reason):
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.submit(reservation, adapter=RecordingAdapter())
        self.assertEqual(caught.exception.reason, reason)
        reservation.refresh_from_db()
        self.assertEqual(reservation.hold_reason, reason)
