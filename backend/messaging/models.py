"""Normalized WhatsApp & Gmail schemas, AI reply options, atomic reservations, and audit logs."""
from datetime import timedelta
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class ChannelType(models.TextChoices):
    WHATSAPP = "whatsapp", "WhatsApp Business"
    GMAIL = "gmail", "Gmail"


class ReplyChoice(models.TextChoices):
    ACCEPT = "accept", "Accept"
    REJECT = "reject", "Reject"
    NEUTRAL = "neutral", "Neutral"


class ReservationState(models.TextChoices):
    PENDING = "pending", "Pending"
    RESERVED = "reserved", "Reserved"
    DISPATCHED = "dispatched", "Dispatched"
    HELD_WINDOW_EXPIRED = "held_window_expired", "Held (24h Window Expired)"
    FAILED = "failed", "Failed"


class DispatchMode(models.TextChoices):
    MANUAL = "manual", "Manual Review"
    AUTOPILOT = "autopilot", "Autopilot"


class ConversationThread(models.Model):
    """Normalized conversation thread for Gmail threadId or WhatsApp contact window."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_threads",
    )
    channel = models.CharField(max_length=20, choices=ChannelType.choices)
    external_thread_id = models.CharField(max_length=255, db_index=True)
    participant_identifier = models.CharField(max_length=255)
    subject = models.CharField(max_length=500, blank=True, default="")
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "conversation_threads"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "channel", "external_thread_id"],
                name="uniq_user_channel_thread",
            )
        ]

    def is_whatsapp_window_open(self, now=None) -> bool:
        """Enforce WhatsApp 24-hour customer service window."""
        if self.channel != ChannelType.WHATSAPP:
            return True
        if self.last_inbound_at is None:
            return False
        current = now or timezone.now()
        return (current - self.last_inbound_at) <= timedelta(hours=24)

    def __str__(self) -> str:
        return f"{self.channel}:{self.external_thread_id} ({self.participant_identifier})"


class InboundMessage(models.Model):
    """Normalized inbound message with strict provider_message_id deduplication."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="inbound_messages",
    )
    thread = models.ForeignKey(
        ConversationThread,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    channel = models.CharField(max_length=20, choices=ChannelType.choices)
    provider_message_id = models.CharField(max_length=255, db_index=True)
    sender_identifier = models.CharField(max_length=255)
    recipient_identifier = models.CharField(max_length=255, blank=True, default="")
    subject = models.CharField(max_length=500, blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    raw_metadata = models.JSONField(default=dict, blank=True)
    is_suppressed = models.BooleanField(default=False)
    suppression_reason = models.CharField(max_length=120, blank=True, default="")
    received_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inbound_messages"
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "channel", "provider_message_id"],
                name="uniq_user_channel_provider_msg",
            )
        ]

    def __str__(self) -> str:
        return f"[{self.channel}] {self.provider_message_id} from {self.sender_identifier}"


class AIReplyOptions(models.Model):
    """Three AI-drafted reply options (Accept, Reject, Neutral) with editable variables."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inbound_message = models.OneToOneField(
        InboundMessage,
        on_delete=models.CASCADE,
        related_name="reply_options",
    )
    accept_text = models.TextField()
    reject_text = models.TextField()
    neutral_text = models.TextField()
    variables = models.JSONField(default=dict, blank=True)
    selected_choice = models.CharField(
        max_length=20,
        choices=ReplyChoice.choices,
        blank=True,
        default="",
    )
    modified_variables = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ai_reply_options"

    def __str__(self) -> str:
        return f"ReplyOptions({self.inbound_message.provider_message_id})"


class MessageDecision(models.Model):
    """Atomic send reservation per inbound message across manual and Autopilot paths."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inbound_message = models.OneToOneField(
        InboundMessage,
        on_delete=models.CASCADE,
        related_name="decision",
    )
    reservation_state = models.CharField(
        max_length=32,
        choices=ReservationState.choices,
        default=ReservationState.PENDING,
    )
    dispatch_mode = models.CharField(
        max_length=20,
        choices=DispatchMode.choices,
        default=DispatchMode.MANUAL,
    )
    selected_option = models.CharField(
        max_length=20,
        choices=ReplyChoice.choices,
        blank=True,
        default="",
    )
    final_body = models.TextField(blank=True, default="")
    provider_response_id = models.CharField(max_length=255, blank=True, default="")
    reserved_at = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "message_decisions"

    def __str__(self) -> str:
        return f"Decision({self.inbound_message.provider_message_id}: {self.reservation_state})"


class AuditLog(models.Model):
    """Immutable audit trail for intake, reservations, blocks, and dispatches."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    inbound_message = models.ForeignKey(
        InboundMessage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=64, db_index=True)
    selected_option = models.CharField(max_length=20, blank=True, default="")
    modified_variables = models.JSONField(default=dict, blank=True)
    provider_response_id = models.CharField(max_length=255, blank=True, default="")
    dispatch_state = models.CharField(max_length=32, blank=True, default="")
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.created_at}] {self.action} ({self.dispatch_state})"
