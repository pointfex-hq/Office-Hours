"""Persistent records for the messaging platform (WBS 1.5).

Schema invariants (B1):
- A provider message is unique per channel, account and provider message ID.
- A contact is scoped to its channel account. The same person on two channels
  stays two contacts; sender references are never merged across channels.
- A conversation is scoped to its channel account (Gmail thread, WhatsApp chat).

No credential values are stored here. ``credential_ref`` and
``integration_token_hash`` hold opaque references and one-way digests only.
"""
import hashlib
import hmac
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


class Channel(models.TextChoices):
    GMAIL = "gmail", "Gmail"
    WHATSAPP = "whatsapp", "WhatsApp Business"


def hash_integration_token(raw_token):
    """One-way digest for an intake token. Raw tokens are never persisted."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class ChannelAccount(models.Model):
    """An authorized channel connection (FR-01, E1 per-channel delegation)."""

    class Mode(models.TextChoices):
        REVIEW = "review", "Review every reply"
        AUTO_SEND = "auto_send", "Auto-send eligible replies"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="channel_accounts",
    )
    channel = models.CharField(max_length=20, choices=Channel.choices)
    account_ref = models.CharField(
        max_length=190,
        help_text="Opaque provider account reference. Never a credential.",
    )
    credential_ref = models.CharField(
        max_length=190,
        blank=True,
        default="",
        help_text="Opaque reference to secret storage. Never a secret value.",
    )
    integration_token_hash = models.CharField(max_length=64, editable=False)
    credentials_ciphertext = models.TextField(
        blank=True,
        default="",
        help_text="Fernet-encrypted provider credentials. Never logged or exported.",
    )
    connection_status = models.CharField(
        max_length=16,
        choices=[
            ("pending", "Pending"),
            ("connected", "Connected"),
            ("error", "Error"),
        ],
        default="pending",
    )
    automation_script_json = models.JSONField(
        default=dict,
        blank=True,
        help_text="Auto-generated webhook/automation configuration for this connection.",
    )
    dry_run = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        help_text="Override DRY_RUN for this connection. Null follows the environment.",
    )
    sync_marker = models.CharField(
        max_length=32,
        blank=True,
        default="",
        help_text="Unix timestamp of the last completed mailbox poll.",
    )
    poll_interval_seconds = models.PositiveSmallIntegerField(
        default=15,
        help_text="Owner-selected Gmail polling interval in seconds.",
    )
    last_polled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of the last successful Gmail poll.",
    )
    mode = models.CharField(
        max_length=20,
        choices=Mode.choices,
        default=Mode.REVIEW,
        help_text="New channels start in review mode (E1). Autopilot = auto-send.",
    )
    paused = models.BooleanField(default=False)
    connected = models.BooleanField(default=True)
    policy_version = models.PositiveIntegerField(
        default=1,
        help_text="Bumped on every delegation change; snapshotted on reservations.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "account_ref"],
                name="uniq_account_per_channel",
            )
        ]

    def __str__(self):
        return f"{self.channel}:{self.account_ref}"

    @staticmethod
    def issue_integration_token():
        """Generate a raw intake token. Show it once, store only its digest."""
        return secrets.token_urlsafe(32)

    def set_integration_token(self, raw_token):
        self.integration_token_hash = hash_integration_token(raw_token)

    def verify_integration_token(self, raw_token):
        return bool(raw_token) and hmac.compare_digest(
            self.integration_token_hash, hash_integration_token(raw_token)
        )


class AllowlistEntry(models.Model):
    """Allowed sender or topic for automatic sending (FR-04)."""

    class Kind(models.TextChoices):
        SENDER = "sender", "Allowed sender"
        TOPIC = "topic", "Allowed topic"

    account = models.ForeignKey(
        ChannelAccount, on_delete=models.CASCADE, related_name="allowlist"
    )
    kind = models.CharField(max_length=10, choices=Kind.choices)
    value = models.CharField(max_length=190)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account", "kind", "value"],
                name="uniq_allowlist_entry",
            )
        ]


class Contact(models.Model):
    """A channel-scoped correspondent identity."""

    account = models.ForeignKey(
        ChannelAccount, on_delete=models.CASCADE, related_name="contacts"
    )
    sender_ref = models.CharField(
        max_length=190,
        help_text="Opaque provider sender reference, scoped to the account.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account", "sender_ref"],
                name="uniq_contact_per_account",
            )
        ]


class Conversation(models.Model):
    """A channel-scoped thread or chat."""

    account = models.ForeignKey(
        ChannelAccount, on_delete=models.CASCADE, related_name="conversations"
    )
    contact = models.ForeignKey(
        Contact, on_delete=models.PROTECT, related_name="conversations"
    )
    provider_conversation_id = models.CharField(max_length=190)
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    service_window_expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="WhatsApp free-form window expiry. Null for other channels.",
    )
    manual_response_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Owner manual reply time; later automation on old work is held.",
    )
    thread_ref = models.CharField(
        max_length=190,
        blank=True,
        default="",
        help_text="Original Message-ID reference for threaded email replies.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account", "provider_conversation_id"],
                name="uniq_conversation_per_account",
            )
        ]


class InboundMessage(models.Model):
    """One normalized inbound provider message, persisted once (B2)."""

    channel = models.CharField(max_length=20, choices=Channel.choices)
    account = models.ForeignKey(
        ChannelAccount, on_delete=models.CASCADE, related_name="inbound_messages"
    )
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="inbound_messages"
    )
    sender = models.ForeignKey(
        Contact, on_delete=models.PROTECT, related_name="inbound_messages"
    )
    provider_message_id = models.CharField(max_length=190)
    direction = models.CharField(max_length=8, default="inbound")
    raw_payload = models.JSONField(
        default=dict,
        blank=True,
        help_text="Sanitized provider payload. Secrets and credentials are stripped.",
    )
    recipient_refs = models.JSONField(
        default=list,
        blank=True,
        help_text="Opaque recipient references from the trusted inbound payload.",
    )
    received_at = models.DateTimeField()
    text = models.TextField(blank=True, default="")
    flags = models.JSONField(
        default=list,
        blank=True,
        help_text="Adapter flags such as attachment, reply_to_mismatch, extension_request.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "account", "provider_message_id"],
                name="uniq_provider_message_per_channel_account",
            )
        ]
        indexes = [
            models.Index(fields=["conversation", "received_at"]),
        ]


class KnowledgeState(models.Model):
    """Published knowledge version marker used for stale-evidence rechecks.

    The retrieval package (WBS 1.3) publishes versions; dispatch only compares
    the published version against the one recorded on the draft.
    """

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="knowledge_state",
    )
    current_version = models.CharField(max_length=64, default="unpublished")
    updated_at = models.DateTimeField(auto_now=True)


class ReplyDraft(models.Model):
    """An immutable draft revision generated from evidence and style."""

    inbound = models.ForeignKey(
        InboundMessage, on_delete=models.CASCADE, related_name="drafts"
    )
    revision = models.PositiveIntegerField()
    body = models.TextField()
    evidence_ids = models.JSONField(default=list, blank=True)
    evidence_version = models.CharField(max_length=64, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="draft_revisions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["inbound", "revision"], name="uniq_draft_revision"
            )
        ]
        ordering = ["-revision"]

    @classmethod
    def latest(cls, inbound):
        return cls.objects.filter(inbound=inbound).order_by("-revision").first()


class ReviewAction(models.Model):
    """Owner action bound to one draft revision (E2).

    Editing creates a new revision and deactivates earlier approvals, so a
    stale revision can never authorize a send. Dismissal and takeover cancel
    pending work.
    """

    class Action(models.TextChoices):
        APPROVE = "approve", "Approve"
        DISMISS = "dismiss", "Dismiss"
        TAKEOVER = "takeover", "Human takeover"

    inbound = models.ForeignKey(
        InboundMessage, on_delete=models.CASCADE, related_name="review_actions"
    )
    draft = models.ForeignKey(
        ReplyDraft,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="review_actions",
    )
    revision = models.PositiveIntegerField()
    recipient = models.CharField(
        max_length=190,
        help_text="Recipient resolved from trusted inbound state at action time.",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="review_actions"
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    active = models.BooleanField(
        default=True,
        help_text="Deactivated when a later edit supersedes this revision.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["inbound", "active"])]


class OutboundReservation(models.Model):
    """One durable dispatch claim per inbound message (E7).

    Manual and automatic paths compete for the same claim. Actor, policy and
    evidence versions are recorded for audit and stale-work detection.
    """

    class Delivery(models.TextChoices):
        NOT_SENT = "not_sent", "No submission"
        QUEUED = "queued", "Queued"
        ACCEPTED = "accepted", "Accepted by provider"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        UNKNOWN = "unknown", "Unknown outcome"
        CANCELLED = "cancelled", "Cancelled"

    class Path(models.TextChoices):
        MANUAL = "manual", "Manual approval"
        AUTOMATIC = "automatic", "Automatic"

    inbound = models.OneToOneField(
        InboundMessage, on_delete=models.CASCADE, related_name="reservation"
    )
    revision = models.PositiveIntegerField()
    path = models.CharField(max_length=12, choices=Path.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reservations",
    )
    recipient = models.CharField(max_length=190)
    policy_version = models.PositiveIntegerField()
    evidence_version = models.CharField(max_length=64, blank=True, default="")
    approval = models.ForeignKey(
        ReviewAction,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reservations",
    )
    delivery = models.CharField(
        max_length=20, choices=Delivery.choices, default=Delivery.NOT_SENT
    )
    hold_reason = models.CharField(max_length=64, blank=True, default="")
    outbound_provider_id = models.CharField(max_length=190, blank=True, default="")
    reply_all = models.BooleanField(
        default=False,
        help_text="For Gmail, include the original To and Cc recipients in this reply.",
    )
    submission_attempts = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    @property
    def dispatchable_states(self):
        return (self.Delivery.QUEUED, self.Delivery.FAILED)

    def mark_submitted(self):
        self.submission_attempts += 1
        self.submitted_at = timezone.now()
        self.save(update_fields=["submission_attempts", "submitted_at", "updated_at"])


class AuditEvent(models.Model):
    """Actor, versions, timestamps, provider ID and delivery state (FR-10)."""

    inbound = models.ForeignKey(
        InboundMessage,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="audit_events",
    )
    reservation = models.ForeignKey(
        OutboundReservation,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    action = models.CharField(max_length=64)
    revision = models.IntegerField(null=True, blank=True)
    policy_version = models.IntegerField(null=True, blank=True)
    evidence_version = models.CharField(max_length=64, blank=True, default="")
    provider_id = models.CharField(max_length=190, blank=True, default="")
    delivery_state = models.CharField(max_length=20, blank=True, default="")
    detail = models.CharField(max_length=190, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["inbound", "action"])]
