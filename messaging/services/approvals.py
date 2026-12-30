"""Owner review operations bound to draft revisions (E2).

- Editing a draft creates a new revision and invalidates earlier approvals.
- An approval records revision, recipient, actor and action.
- A stale revision can never authorize a send.
- Dismissal and takeover cancel pending work and hold later automation.
"""
from django.db import transaction
from django.utils import timezone

from messaging.models import (
    AuditEvent,
    Conversation,
    InboundMessage,
    OutboundReservation,
    ReplyDraft,
    ReviewAction,
)


class ReviewError(Exception):
    code = "review_error"
    status = 400


class StaleRevisionError(ReviewError):
    code = "stale_revision"


def _trusted_recipient(inbound):
    """Resolve the recipient from trusted inbound state only."""
    return inbound.sender.sender_ref


@transaction.atomic
def save_draft(inbound, *, body, evidence_ids=None, evidence_version="", actor=None):
    """Create the next immutable draft revision. Editing invalidates approval."""
    latest = ReplyDraft.latest(inbound)
    revision = (latest.revision + 1) if latest else 1
    draft = ReplyDraft.objects.create(
        inbound=inbound,
        revision=revision,
        body=body,
        evidence_ids=list(evidence_ids or []),
        evidence_version=evidence_version,
        created_by=actor,
    )
    invalidated = ReviewAction.objects.filter(
        inbound=inbound, active=True, action=ReviewAction.Action.APPROVE
    ).update(active=False)
    AuditEvent.objects.create(
        inbound=inbound,
        actor=actor,
        action="review.edit",
        revision=revision,
        evidence_version=evidence_version,
        detail=f"invalidated={invalidated}",
    )
    return draft


@transaction.atomic
def approve(inbound, revision, *, actor):
    """Bind an owner approval to exactly one draft revision."""
    draft = ReplyDraft.objects.filter(inbound=inbound, revision=revision).first()
    if draft is None:
        raise StaleRevisionError("Unknown revision")
    if ReplyDraft.latest(inbound).revision != revision:
        raise StaleRevisionError("Editing created a newer revision; review again")
    ReviewAction.objects.filter(
        inbound=inbound, active=True, action=ReviewAction.Action.APPROVE
    ).update(active=False)
    action = ReviewAction.objects.create(
        inbound=inbound,
        draft=draft,
        revision=revision,
        recipient=_trusted_recipient(inbound),
        actor=actor,
        action=ReviewAction.Action.APPROVE,
    )
    AuditEvent.objects.create(
        inbound=inbound,
        actor=actor,
        action="review.approve",
        revision=revision,
        evidence_version=draft.evidence_version,
        detail=f"recipient={action.recipient}",
    )
    return action


def _cancel_pending(inbound, actor, action_name):
    # Never erase an in-flight or uncertain provider outcome. A queued row
    # with submission_attempts > 0 may already have reached the provider, and
    # UNKNOWN must remain reconcilable rather than becoming a false cancel.
    cancelled = OutboundReservation.objects.filter(
        inbound=inbound,
        submission_attempts=0,
        delivery__in=[
            OutboundReservation.Delivery.NOT_SENT,
            OutboundReservation.Delivery.QUEUED,
            OutboundReservation.Delivery.FAILED,
        ],
    ).update(delivery=OutboundReservation.Delivery.CANCELLED, hold_reason=action_name)
    AuditEvent.objects.create(
        inbound=inbound,
        actor=actor,
        action=action_name,
        detail=f"cancelled_reservations={cancelled}",
    )
    return cancelled


@transaction.atomic
def dismiss(inbound, *, actor):
    """Dismiss the item and cancel pending work."""
    ReviewAction.objects.filter(
        inbound=inbound, active=True, action=ReviewAction.Action.APPROVE
    ).update(active=False)
    ReviewAction.objects.create(
        inbound=inbound,
        draft=ReplyDraft.latest(inbound),
        revision=ReplyDraft.latest(inbound).revision if ReplyDraft.latest(inbound) else 0,
        recipient=_trusted_recipient(inbound),
        actor=actor,
        action=ReviewAction.Action.DISMISS,
    )
    return _cancel_pending(inbound, actor, "review.dismiss")


@transaction.atomic
def takeover(inbound, *, actor):
    """Human takeover: cancel pending work and hold later automation."""
    ReviewAction.objects.filter(
        inbound=inbound, active=True, action=ReviewAction.Action.APPROVE
    ).update(active=False)
    latest = ReplyDraft.latest(inbound)
    ReviewAction.objects.create(
        inbound=inbound,
        draft=latest,
        revision=latest.revision if latest else 0,
        recipient=_trusted_recipient(inbound),
        actor=actor,
        action=ReviewAction.Action.TAKEOVER,
    )
    Conversation.objects.filter(pk=inbound.conversation_id).update(
        manual_response_at=timezone.now()
    )
    return _cancel_pending(inbound, actor, "review.takeover")


def active_approval(inbound, revision):
    """Return the live approval for a revision, or None when invalidated."""
    return (
        ReviewAction.objects.filter(
            inbound=inbound,
            revision=revision,
            active=True,
            action=ReviewAction.Action.APPROVE,
        )
        .order_by("-created_at")
        .first()
    )
