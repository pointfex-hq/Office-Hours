"""E15 and F5 — dispatch races, restart recovery and AT-06 scenarios.

Done when verified — ten replays and concurrent approvals cause at most one
submission per message, a restart during uncertain delivery preserves the
recorded attempt in a held state until reconciliation, and the AT-06
recovery round (double approval, pause, source change and lost
acknowledgment) passes on both channel adapters with dispatch counts and
audit records.
"""
import threading
import unittest

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase

from messaging.adapters import RecordingAdapter
from messaging.models import AuditEvent, OutboundReservation
from messaging.services import delegation, dispatch
from messaging.services.intake import persist_inbound
from messaging.tests.factories import (
    approve_latest,
    make_account,
    make_draft,
    make_inbound,
    make_owner,
    message_payload,
    publish_knowledge,
)
from messaging.models import Channel


class RaceAndRestartTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)

    def test_ten_replays_cause_at_most_one_submission(self):
        # Ten intake replays collapse into one inbound message.
        for _ in range(10):
            persist_inbound(message_payload(self.account), account=self.account)
        self.assertEqual(self.account.inbound_messages.count(), 1)

        adapter = RecordingAdapter()
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        dispatch.submit(reservation, adapter=adapter)
        for _ in range(9):
            with self.assertRaises(dispatch.NotDispatchable):
                dispatch.submit(reservation, adapter=adapter)

        reservation.refresh_from_db()
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(reservation.submission_attempts, 1)

    def test_uncertain_outcome_is_frozen_until_reconciled(self):
        adapter = RecordingAdapter(fail_times=1)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        dispatch.submit(reservation, adapter=adapter)

        # A worker restart preserves the recorded attempt in unknown state.
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.UNKNOWN)
        self.assertEqual(reservation.submission_attempts, 1)

        # Unknown outcomes freeze retries.
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.submit(reservation, adapter=RecordingAdapter())
        self.assertIn("unknown", caught.exception.reason)

        # Reconciliation resolves the uncertainty without a second submission.
        dispatch.reconcile(
            reservation, outcome="accepted", provider_id="prov-9", actor=self.owner
        )
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.ACCEPTED)
        self.assertEqual(reservation.outbound_provider_id, "prov-9")
        self.assertEqual(len(adapter.calls), 1)
        actions = AuditEvent.objects.filter(reservation=reservation).values_list(
            "action", flat=True
        )
        self.assertIn("dispatch.submit", actions)
        self.assertIn("dispatch.reconcile", actions)

    def test_reconciliation_is_only_for_unknown_outcomes(self):
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        dispatch.submit(reservation, adapter=RecordingAdapter())
        with self.assertRaises(dispatch.NotReconcilable):
            dispatch.reconcile(reservation, outcome="failed", actor=self.owner)

    def test_failed_submission_is_eligible_for_controlled_retry(self):
        adapter = RecordingAdapter(outcome="failed")
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        dispatch.submit(reservation, adapter=adapter)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.FAILED)

        retry_adapter = RecordingAdapter(provider_id="prov-2")
        dispatch.submit(reservation, adapter=retry_adapter)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.ACCEPTED)
        self.assertEqual(reservation.submission_attempts, 2)


class ConcurrentApprovalTests(TransactionTestCase):
    """Concurrent approvals race for one durable claim (NFR-02)."""

    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)

    @unittest.skipUnless(
        connection.vendor == "postgresql", "row-lock arbitration requires PostgreSQL"
    )
    def test_concurrent_approvals_yield_one_submission(self):
        adapter = RecordingAdapter()
        barrier = threading.Barrier(2, timeout=10)

        def race(label):
            try:
                barrier.wait()
                reservation = dispatch.reserve(
                    self.inbound, revision=1, path="manual", actor=self.owner
                )
                dispatch.submit(reservation, adapter=adapter)
            except (dispatch.ReservationConflict, dispatch.NotDispatchable):
                pass
            except Exception as error:  # pragma: no cover - diagnostic path
                raise AssertionError(f"{label}: {error!r}")
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=race, args=("first",)),
            threading.Thread(target=race, args=("second",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        self.assertEqual(len(adapter.calls), 1)
        reservation = OutboundReservation.objects.get(inbound=self.inbound)
        self.assertEqual(reservation.submission_attempts, 1)


class At06RecoveryTests(TestCase):
    """F5 — the AT-06 recovery round on both channel adapters."""

    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.accounts = [
            make_account(self.owner, Channel.GMAIL, "demo-mail"),
            make_account(self.owner, Channel.WHATSAPP, "demo-chat"),
        ]

    def new_inbound(self, account, provider_message_id):
        conversation = f"thread-{provider_message_id}" if account.channel == "gmail" else f"chat-{provider_message_id}"
        inbound = make_inbound(
            account,
            conversation_id=conversation,
            provider_message_id=provider_message_id,
        )
        make_draft(inbound)
        approve_latest(inbound, self.owner)
        return inbound

    def test_double_approval_causes_one_submission_per_channel(self):
        for index, account in enumerate(self.accounts):
            inbound = self.new_inbound(account, f"msg-{index}")
            # Two approvals for the same revision still yield one submission.
            approve_latest(inbound, self.owner)
            adapter = RecordingAdapter()
            reservation = dispatch.reserve(
                inbound, revision=1, path="manual", actor=self.owner
            )
            dispatch.submit(reservation, adapter=adapter)
            with self.assertRaises(dispatch.ReservationConflict):
                dispatch.reserve(inbound, revision=1, path="manual", actor=self.owner)
            self.assertEqual(len(adapter.calls), 1)
            self.assertEqual(dispatch.dispatch_counts(inbound)["submission_attempts"], 1)

    def test_pause_then_resume_holds_and_releases(self):
        for index, account in enumerate(self.accounts):
            inbound = self.new_inbound(account, f"pause-{index}")
            reservation = dispatch.reserve(
                inbound, revision=1, path="manual", actor=self.owner
            )
            delegation.pause_channel(account, self.owner)
            with self.assertRaises(dispatch.NotDispatchable) as caught:
                dispatch.submit(reservation, adapter=RecordingAdapter())
            self.assertEqual(caught.exception.reason, "paused")

            delegation.resume_channel(account, self.owner)
            # The policy change is visible to the recheck; re-review rebinds.
            approval = approve_latest(inbound, self.owner)
            reservation = dispatch.rebind(
                reservation, revision=1, actor=self.owner, approval=approval
            )
            result = dispatch.submit(reservation, adapter=RecordingAdapter())
            self.assertEqual(result.delivery, "accepted")

    def test_source_change_holds_until_re_review(self):
        for index, account in enumerate(self.accounts):
            inbound = self.new_inbound(account, f"source-{index}")
            reservation = dispatch.reserve(
                inbound, revision=1, path="manual", actor=self.owner
            )
            publish_knowledge(self.owner, "v2")
            with self.assertRaises(dispatch.NotDispatchable) as caught:
                dispatch.submit(reservation, adapter=RecordingAdapter())
            self.assertEqual(caught.exception.reason, "evidence_superseded")

            make_draft(inbound, evidence_version="v2")
            approval = approve_latest(inbound, self.owner)
            reservation = dispatch.rebind(
                reservation, revision=2, actor=self.owner, approval=approval
            )
            result = dispatch.submit(reservation, adapter=RecordingAdapter())
            self.assertEqual(result.delivery, "accepted")

    def test_restart_after_lost_acknowledgment_reconciles(self):
        for index, account in enumerate(self.accounts):
            inbound = self.new_inbound(account, f"lost-{index}")
            adapter = RecordingAdapter(fail_times=1)
            reservation = dispatch.reserve(
                inbound, revision=1, path="manual", actor=self.owner
            )
            dispatch.submit(reservation, adapter=adapter)

            # Restart: the durable attempt survives with an unknown outcome.
            reservation.refresh_from_db()
            self.assertEqual(reservation.delivery, "unknown")
            self.assertEqual(reservation.submission_attempts, 1)
            with self.assertRaises(dispatch.NotDispatchable):
                dispatch.submit(reservation, adapter=RecordingAdapter())

            dispatch.reconcile(reservation, outcome="accepted", actor=self.owner)
            reservation.refresh_from_db()
            self.assertEqual(reservation.delivery, "accepted")
            self.assertEqual(len(adapter.calls), 1)

    def test_audit_records_cover_the_recovery_round(self):
        account = self.accounts[0]
        inbound = self.new_inbound(account, "audit-1")
        reservation = dispatch.reserve(
            inbound, revision=1, path="manual", actor=self.owner
        )
        dispatch.submit(reservation, adapter=RecordingAdapter())
        actions = set(
            AuditEvent.objects.filter(inbound=inbound).values_list("action", flat=True)
        )
        for expected in ("review.edit", "review.approve", "dispatch.reserve", "dispatch.submit"):
            self.assertIn(expected, actions)
        event = AuditEvent.objects.filter(
            reservation=reservation, action="dispatch.submit"
        ).get()
        reservation.refresh_from_db()
        self.assertEqual(event.actor, self.owner)
        self.assertEqual(event.revision, 1)
        self.assertEqual(event.policy_version, reservation.policy_version)
        self.assertEqual(event.delivery_state, "accepted")
        self.assertEqual(event.provider_id, reservation.outbound_provider_id)
