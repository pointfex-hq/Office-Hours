"""Atomic reservation and channel dispatch guard services."""
import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import (
    AuditLog,
    DispatchMode,
    InboundMessage,
    MessageDecision,
    ReservationState,
)


class AlreadyReservedError(Exception):
    """Raised when an inbound message already has an active/completed send reservation."""


class WhatsAppWindowExpiredError(Exception):
    """Raised when attempting a free-form WhatsApp reply outside the 24-hour window."""


class SuppressedMessageError(Exception):
    """Raised when attempting to reply to a suppressed message (e.g., bounce/list)."""


def reserve_and_record_dispatch(
    inbound_message: InboundMessage,
    user,
    selected_option: str,
    final_body: str,
    dispatch_mode: str = DispatchMode.MANUAL,
    modified_variables: dict | None = None,
    provider_response_id: str | None = None,
) -> MessageDecision:
    """Acquire an atomic send reservation for an inbound message and record audit trail.

    Enforces:
    - FR-11 / NFR-02: At most one reservation per inbound message across concurrent requests.
    - FR-10: WhatsApp 24-hour customer service window re-check immediately before dispatch.
    - FR-12: Immutable audit trail entry.
    """
    window_expired = False

    with transaction.atomic():
        locked_msg = (
            InboundMessage.objects.select_for_update()
            .select_related("thread")
            .get(id=inbound_message.id, user=user)
        )

        if locked_msg.is_suppressed:
            raise SuppressedMessageError(f"Message suppressed: {locked_msg.suppression_reason}")

        existing = MessageDecision.objects.select_for_update().filter(inbound_message=locked_msg).first()
        if existing and existing.reservation_state in (
            ReservationState.RESERVED,
            ReservationState.DISPATCHED,
        ):
            raise AlreadyReservedError("Inbound message already has a send reservation.")

        # Recheck WhatsApp 24-hour service window immediately before dispatch
        if not locked_msg.thread.is_whatsapp_window_open():
            MessageDecision.objects.update_or_create(
                inbound_message=locked_msg,
                defaults={
                    "reservation_state": ReservationState.HELD_WINDOW_EXPIRED,
                    "dispatch_mode": dispatch_mode,
                    "selected_option": selected_option,
                    "final_body": final_body,
                },
            )
            AuditLog.objects.create(
                user=user,
                inbound_message=locked_msg,
                action="window_blocked",
                selected_option=selected_option,
                modified_variables=modified_variables or {},
                dispatch_state=ReservationState.HELD_WINDOW_EXPIRED,
                details={"reason": "WhatsApp 24-hour service window expired"},
            )
            window_expired = True
        else:
            now = timezone.now()
            resolved_provider_id = provider_response_id or f"sim_{locked_msg.channel}_{uuid.uuid4().hex[:12]}"

            try:
                if existing:
                    existing.reservation_state = ReservationState.DISPATCHED
                    existing.dispatch_mode = dispatch_mode
                    existing.selected_option = selected_option
                    existing.final_body = final_body
                    existing.provider_response_id = resolved_provider_id
                    existing.reserved_at = existing.reserved_at or now
                    existing.dispatched_at = now
                    existing.save()
                    decision = existing
                else:
                    decision = MessageDecision.objects.create(
                        inbound_message=locked_msg,
                        reservation_state=ReservationState.DISPATCHED,
                        dispatch_mode=dispatch_mode,
                        selected_option=selected_option,
                        final_body=final_body,
                        provider_response_id=resolved_provider_id,
                        reserved_at=now,
                        dispatched_at=now,
                    )
            except IntegrityError as exc:
                raise AlreadyReservedError("Concurrent reservation conflict.") from exc

            AuditLog.objects.create(
                user=user,
                inbound_message=locked_msg,
                action="dispatched",
                selected_option=selected_option,
                modified_variables=modified_variables or {},
                provider_response_id=resolved_provider_id,
                dispatch_state=ReservationState.DISPATCHED,
                details={"dispatch_mode": dispatch_mode, "thread_id": locked_msg.thread.external_thread_id},
            )
            return decision

    if window_expired:
        raise WhatsAppWindowExpiredError(
            "WhatsApp 24-hour customer service window has expired; free-form reply blocked."
        )
