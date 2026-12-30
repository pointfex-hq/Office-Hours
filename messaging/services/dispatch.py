"""Dispatch authorization service (E7, E8, E15, F5).

Reservation (E7)
    Manual and automatic paths share one durable claim per inbound message.
    Parallel claims cannot both submit; only the winning claim records actor,
    policy and evidence versions.

Recheck (E8)
    Immediately before dispatch the service revalidates channel eligibility,
    pause, the current conversation state and the evidence behind the draft.
    New inbound traffic or a prior manual response holds stale work.

Races and restart (E15)
    Ten replays and concurrent approvals cause at most one submission per
    message. An uncertain outcome is frozen as ``unknown`` and preserved across
    worker restarts until reconciliation resolves it. Unknown outcomes are
    never retried blindly.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from messaging.adapters import N8nAdapter, TransportError
from messaging.models import (
    AuditEvent,
    ChannelAccount,
    Conversation,
    KnowledgeState,
    OutboundReservation,
    ReplyDraft,
)
from messaging.services import delegation
from messaging.services.approvals import active_approval


class DispatchError(Exception):
    code = "dispatch_error"
    status = 400


class ReservationConflict(DispatchError):
    code = "reservation_conflict"
    status = 409


class NotDispatchable(DispatchError):
    code = "not_dispatchable"
    status = 409

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


class NotReconcilable(DispatchError):
    code = "not_reconcilable"
    status = 409


def _audit(reservation, action, actor=None, detail="", delivery_state=None):
    AuditEvent.objects.create(
        inbound=reservation.inbound,
        reservation=reservation,
        actor=actor or reservation.actor,
        action=action,
        revision=reservation.revision,
        policy_version=reservation.policy_version,
        evidence_version=reservation.evidence_version,
        provider_id=reservation.outbound_provider_id,
        delivery_state=delivery_state or reservation.delivery,
        detail=detail,
    )


@transaction.atomic
def reserve(inbound, *, revision, path, actor=None, approval=None):
    """Atomically claim the single dispatch slot for one inbound message."""
    if path not in OutboundReservation.Path.values:
        raise DispatchError("Unknown dispatch path")
    locked = type(inbound).objects.select_for_update().get(pk=inbound.pk)
    draft = ReplyDraft.objects.filter(inbound=locked, revision=revision).first()
    if draft is None:
        raise DispatchError("Unknown draft revision")
    account = locked.account
    try:
        with transaction.atomic():
            reservation = OutboundReservation.objects.create(
                inbound=locked,
                revision=revision,
                path=path,
                actor=actor,
                recipient=locked.sender.sender_ref,
                policy_version=account.policy_version,
                evidence_version=draft.evidence_version,
                approval=approval,
                delivery=OutboundReservation.Delivery.QUEUED,
            )
    except IntegrityError:
        # One durable claim per inbound message across manual and auto paths.
        raise ReservationConflict(
            "A reservation already exists for this inbound message"
        ) from None
    _audit(
        reservation,
        "dispatch.reserve",
        actor=actor,
        detail=f"path={path}",
        delivery_state=OutboundReservation.Delivery.QUEUED,
    )
    return reservation


@transaction.atomic
def rebind(reservation, *, revision, actor=None, approval=None):
    """Point an unsubscribed claim at a freshly reviewed revision.

    The single reservation per inbound message is preserved; stale work is
    re-reviewed rather than duplicated (FR-09).
    """
    locked = type(reservation).objects.select_for_update().get(pk=reservation.pk)
    if locked.delivery not in (
        OutboundReservation.Delivery.NOT_SENT,
        OutboundReservation.Delivery.QUEUED,
    ) or locked.submission_attempts:
        raise NotDispatchable(f"delivery is {locked.delivery}")
    draft = ReplyDraft.objects.filter(inbound=locked.inbound, revision=revision).first()
    if draft is None:
        raise DispatchError("Unknown draft revision")
    locked.revision = revision
    locked.evidence_version = draft.evidence_version
    locked.approval = approval
    locked.hold_reason = ""
    locked.save(
        update_fields=["revision", "evidence_version", "approval", "hold_reason", "updated_at"]
    )
    _audit(locked, "dispatch.rebind", actor=actor, detail=f"revision={revision}")
    return locked


def precheck(reservation):
    """Return a hold reason, or None when the send may proceed."""
    inbound = reservation.inbound
    account = inbound.account
    conversation = inbound.conversation

    reason = delegation.dispatch_blockers(account)
    if reason:
        return reason

    if (
        account.channel == "whatsapp"
        and conversation.service_window_expires_at
        and conversation.service_window_expires_at <= timezone.now()
    ):
        return "outside_service_window"

    latest_inbound = (
        type(inbound).objects.filter(conversation=conversation)
        .order_by("-received_at", "-pk")
        .first()
    )
    if latest_inbound.pk != inbound.pk:
        return "new_inbound"

    if (
        conversation.manual_response_at
        and conversation.manual_response_at > reservation.created_at
    ):
        return "manual_response"

    if reservation.recipient != inbound.sender.sender_ref:
        return "recipient_mismatch"

    draft = ReplyDraft.objects.filter(inbound=inbound, revision=reservation.revision).first()
    if draft is None:
        return "draft_removed"

    knowledge = KnowledgeState.objects.filter(owner=account.owner).first()
    current_version = knowledge.current_version if knowledge else ""
    if draft.evidence_version != current_version:
        return "evidence_superseded"

    if reservation.path == OutboundReservation.Path.MANUAL:
        approval = active_approval(inbound, reservation.revision)
        if approval is None:
            return "stale_approval"
    else:
        from accounts.models import SystemSettings

        if not SystemSettings.get().autopilot_master_enabled:
            return "master_disabled"
        if account.mode != ChannelAccount.Mode.AUTO_SEND:
            return "review_mode"
        if reservation.policy_version != account.policy_version:
            return "policy_changed"
        if not delegation.sender_allowed(account, reservation.recipient):
            return "sender_not_allowed"
        flags = inbound.flags or []
        always_review = {"extension_request", "human_requested", "attachment"}
        if always_review.intersection(flags):
            return "always_review_exception"
        topics = [str(flag) for flag in flags if str(flag).startswith("topic:")]
        for topic in topics:
            if not delegation.topic_allowed(account, topic.split(":", 1)[1]):
                return "topic_not_allowed"
    return None


def _prepare(reservation, *, claim):
    """Recheck and persist the outcome in one transaction.

    Returns ``(reservation, hold_reason)``. A hold is committed even though
    the caller then refuses to dispatch, so operators can always see why
    work is held. ``claim`` records the durable submission attempt.
    """
    with transaction.atomic():
        locked = type(reservation).objects.select_for_update().get(pk=reservation.pk)
        if locked.delivery not in (
            OutboundReservation.Delivery.QUEUED,
            OutboundReservation.Delivery.FAILED,
        ):
            raise NotDispatchable(f"delivery is {locked.delivery}")
        reason = precheck(locked)
        locked.hold_reason = reason or ""
        locked.save(update_fields=["hold_reason", "updated_at"])
        if reason:
            _audit(locked, "dispatch.hold", detail=f"reason={reason}")
            return locked, reason
        if claim:
            locked.mark_submitted()
        return locked, None


def recheck(reservation):
    """Revalidate immediately before dispatch and persist the hold reason."""
    locked, reason = _prepare(reservation, claim=False)
    if reason:
        raise NotDispatchable(reason)
    return locked


def _default_adapter(account):
    """Live-ready default: n8n transport when configured, provider API else."""
    from django.conf import settings as django_settings

    if getattr(django_settings, "N8N_DISPATCH_URL", ""):
        return N8nAdapter()
    from messaging.providers import build_adapter

    return build_adapter(account)


def submit(reservation, *, adapter=None, body=None):
    """Recheck, submit once and record the outcome durably."""
    if adapter is None:
        adapter = _default_adapter(reservation.inbound.account)
    claimed, reason = _prepare(reservation, claim=True)
    if reason:
        raise NotDispatchable(reason)
    draft = ReplyDraft.objects.get(inbound=claimed.inbound, revision=claimed.revision)
    try:
        result = adapter.send_reply(
            account=claimed.inbound.account,
            conversation=claimed.inbound.conversation,
            recipient_ref=claimed.recipient,
            text=body if body is not None else draft.body,
            reservation_id=claimed.pk,
        )
    except Exception:
        # Any failure past this point leaves the outcome uncertain: the call
        # may or may not have reached the provider. Freeze for reconciliation
        # instead of risking a double send.
        claimed.delivery = OutboundReservation.Delivery.UNKNOWN
        claimed.save(update_fields=["delivery", "updated_at"])
        _audit(claimed, "dispatch.submit", detail="outcome=unknown")
        return claimed

    outcome = result.outcome
    if outcome == "accepted":
        claimed.delivery = OutboundReservation.Delivery.ACCEPTED
        claimed.outbound_provider_id = result.provider_id
    elif outcome == "delivered":
        claimed.delivery = OutboundReservation.Delivery.DELIVERED
        claimed.outbound_provider_id = result.provider_id
    elif outcome == "failed":
        claimed.delivery = OutboundReservation.Delivery.FAILED
    else:
        claimed.delivery = OutboundReservation.Delivery.UNKNOWN
    claimed.save(update_fields=["delivery", "outbound_provider_id", "updated_at"])
    _audit(
        claimed,
        "dispatch.submit",
        detail=f"outcome={outcome}",
        delivery_state=claimed.delivery,
    )
    return claimed


@transaction.atomic
def reconcile(reservation, *, outcome, provider_id="", actor=None):
    """Resolve an unknown outcome before any retry is considered."""
    locked = type(reservation).objects.select_for_update().get(pk=reservation.pk)
    if locked.delivery != OutboundReservation.Delivery.UNKNOWN:
        raise NotReconcilable("Only unknown outcomes await reconciliation")
    if outcome not in (
        OutboundReservation.Delivery.ACCEPTED,
        OutboundReservation.Delivery.DELIVERED,
        OutboundReservation.Delivery.FAILED,
    ):
        raise DispatchError("Reconciliation needs accepted, delivered or failed")
    locked.delivery = outcome
    if provider_id:
        locked.outbound_provider_id = provider_id
    locked.save(update_fields=["delivery", "outbound_provider_id", "updated_at"])
    _audit(locked, "dispatch.reconcile", actor=actor, detail=f"outcome={outcome}")
    return locked


def dispatch_counts(inbound):
    """Submission counters used as recovery evidence (F5, E15)."""
    try:
        reservation = inbound.reservation
    except OutboundReservation.DoesNotExist:
        return {"reservations": 0, "submission_attempts": 0}
    return {
        "reservations": 1,
        "submission_attempts": reservation.submission_attempts,
    }
