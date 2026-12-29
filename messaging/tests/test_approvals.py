"""E2 — owner approval bound to a draft revision.

Done when verified — the stored action records revision, recipient, actor and
action; editing invalidates approval; dismissal and takeover cancel pending
work. (The review-screen half of E2 belongs to the portal package.)
"""
from django.test import TestCase

from messaging.adapters import RecordingAdapter
from messaging.models import OutboundReservation, ReplyDraft, ReviewAction
from messaging.services import approvals, dispatch
from messaging.tests.factories import (
    approve_latest,
    make_account,
    make_draft,
    make_inbound,
    make_owner,
    publish_knowledge,
)


class ApprovalTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)

    def test_approval_records_revision_recipient_actor_and_action(self):
        make_draft(self.inbound)
        action = approve_latest(self.inbound, self.owner)
        self.assertEqual(action.action, ReviewAction.Action.APPROVE)
        self.assertEqual(action.revision, 1)
        self.assertEqual(action.recipient, "student-1")  # trusted inbound state
        self.assertEqual(action.actor, self.owner)
        self.assertTrue(action.active)

    def test_editing_invalidates_the_previous_approval(self):
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)
        make_draft(self.inbound, body="Please submit a DOCX.")

        previous = ReviewAction.objects.get(action=ReviewAction.Action.APPROVE)
        self.assertFalse(previous.active)
        self.assertIsNone(approvals.active_approval(self.inbound, 1))

    def test_stale_revision_cannot_authorize(self):
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)
        make_draft(self.inbound, body="Updated answer.")
        with self.assertRaises(approvals.StaleRevisionError):
            approvals.approve(self.inbound, 1, actor=self.owner)
        self.assertIsNone(approvals.active_approval(self.inbound, 1))

    def test_latest_revision_approves_again(self):
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)
        make_draft(self.inbound, body="Updated answer.")
        action = approve_latest(self.inbound, self.owner)
        self.assertEqual(action.revision, 2)
        self.assertIsNotNone(approvals.active_approval(self.inbound, 2))

    def test_manual_dispatch_requires_a_live_approval(self):
        make_draft(self.inbound)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        with self.assertRaises(dispatch.NotDispatchable) as caught:
            dispatch.recheck(reservation)
        self.assertEqual(caught.exception.reason, "stale_approval")

    def test_dismissal_cancels_pending_work(self):
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        cancelled = approvals.dismiss(self.inbound, actor=self.owner)
        self.assertEqual(cancelled, 1)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.CANCELLED)

    def test_takeover_cancels_pending_work_and_holds_later_automation(self):
        make_draft(self.inbound)
        approve_latest(self.inbound, self.owner)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        approvals.takeover(self.inbound, actor=self.owner)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.CANCELLED)
        self.inbound.conversation.refresh_from_db()
        self.assertIsNotNone(self.inbound.conversation.manual_response_at)

        # The single claim stays cancelled: a later edit and approval cannot
        # fire new automation over the human reply.
        make_draft(self.inbound, body="Automated follow-up.")
        approve_latest(self.inbound, self.owner)
        with self.assertRaises(dispatch.ReservationConflict):
            dispatch.reserve(self.inbound, revision=2, path="manual", actor=self.owner)
        with self.assertRaises(dispatch.NotDispatchable):
            dispatch.submit(reservation, adapter=RecordingAdapter())
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.CANCELLED)

    def test_dismissal_preserves_unknown_outcome_for_reconciliation(self):
        make_draft(self.inbound)
        reservation = dispatch.reserve(
            self.inbound, revision=1, path="manual", actor=self.owner
        )
        reservation.delivery = OutboundReservation.Delivery.UNKNOWN
        reservation.submission_attempts = 1
        reservation.save(update_fields=["delivery", "submission_attempts"])

        cancelled = approvals.dismiss(self.inbound, actor=self.owner)

        self.assertEqual(cancelled, 0)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, OutboundReservation.Delivery.UNKNOWN)
        self.assertEqual(reservation.submission_attempts, 1)

    def test_draft_revisions_are_immutable_and_ordered(self):
        first = make_draft(self.inbound)
        second = make_draft(self.inbound, body="Second revision.")
        self.assertEqual((first.revision, second.revision), (1, 2))
        self.assertEqual(ReplyDraft.latest(self.inbound).revision, 2)
        self.assertEqual(ReplyDraft.objects.filter(inbound=self.inbound).count(), 2)
