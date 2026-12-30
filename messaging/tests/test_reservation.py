"""E7 — atomic outbound reservation.

Done when verified — manual and automatic paths share one durable claim,
parallel claims cannot both submit, and actor, policy and evidence versions
are saved on the claim.
"""
import threading
import unittest

from django.db import connection, connections
from django.test import TestCase, TransactionTestCase

from messaging.models import OutboundReservation
from messaging.services import delegation, dispatch
from messaging.tests.factories import (
    approve_latest,
    make_account,
    make_draft,
    make_inbound,
    make_owner,
    publish_knowledge,
)


class ReservationTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)
        self.draft = make_draft(self.inbound)

    def test_manual_and_automatic_paths_share_one_claim(self):
        dispatch.reserve(self.inbound, revision=1, path="manual", actor=self.owner)
        with self.assertRaises(dispatch.ReservationConflict):
            dispatch.reserve(self.inbound, revision=1, path="automatic")
        self.assertEqual(OutboundReservation.objects.count(), 1)

    def test_reservation_records_actor_policy_and_evidence_versions(self):
        approve_latest(self.inbound, self.owner)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        self.assertEqual(reservation.actor, self.owner)
        self.assertEqual(reservation.policy_version, self.account.policy_version)
        self.assertEqual(reservation.evidence_version, self.draft.evidence_version)
        self.assertEqual(reservation.revision, 1)
        self.assertEqual(reservation.recipient, "student-1")
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.QUEUED)

    def test_policy_change_is_recorded_on_later_claims(self):
        approve_latest(self.inbound, self.owner)
        delegation.pause_channel(self.account, self.owner)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        self.assertEqual(reservation.policy_version, 2)
        self.assertNotEqual(reservation.policy_version, 1)

    def test_one_reservation_per_inbound_even_across_revisions(self):
        make_draft(self.inbound, body="Second revision.")
        approve_latest(self.inbound, self.owner)
        dispatch.reserve(self.inbound, revision=2, path="manual", actor=self.owner)
        with self.assertRaises(dispatch.ReservationConflict):
            dispatch.reserve(self.inbound, revision=2, path="manual", actor=self.owner)
        self.assertEqual(OutboundReservation.objects.count(), 1)

    def test_unknown_revision_is_rejected(self):
        with self.assertRaises(dispatch.DispatchError):
            dispatch.reserve(self.inbound, revision=9, path="manual", actor=self.owner)


class ConcurrentClaimTests(TransactionTestCase):
    """Parallel claims cannot both submit (NFR-02)."""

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
    def test_parallel_claims_yield_exactly_one_winner(self):
        outcomes = []
        barrier = threading.Barrier(2, timeout=10)

        def claim(label):
            try:
                barrier.wait()
                reservation = dispatch.reserve(
                    self.inbound, revision=1, path="manual", actor=self.owner
                )
                outcomes.append((label, "won", reservation.pk))
            except dispatch.ReservationConflict:
                outcomes.append((label, "conflict", None))
            except Exception as error:  # pragma: no cover - diagnostic path
                outcomes.append((label, "error", repr(error)))
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=claim, args=("first",)),
            threading.Thread(target=claim, args=("second",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        results = sorted(outcome[1] for outcome in outcomes)
        self.assertEqual(results, ["conflict", "won"])
        self.assertEqual(OutboundReservation.objects.count(), 1)
