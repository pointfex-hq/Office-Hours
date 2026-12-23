"""Draft bundles: three AI reply options per inbound message."""
from django.db import models

from messaging.models import InboundMessage


class DraftBundle(models.Model):
    """Three polished reply options plus extraction metadata (E3, FR-07).

    ``accept_text``, ``reject_text`` and ``neutral_text`` are templates with
    ``{{variable}}`` placeholders. The owner picks an option, may edit the
    extracted variables, and the final body becomes a ReplyDraft revision.
    """

    class Option(models.TextChoices):
        ACCEPT = "accept", "Accept"
        REJECT = "reject", "Reject"
        NEUTRAL = "neutral", "Neutral"

    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting review"
        APPROVED = "approved", "Approved"
        DISMISSED = "dismissed", "Dismissed"
        TAKEOVER = "takeover", "Human takeover"
        SENT = "sent", "Sent"

    inbound = models.OneToOneField(
        InboundMessage, on_delete=models.CASCADE, related_name="draft_bundle"
    )
    accept_text = models.TextField(blank=True, default="")
    reject_text = models.TextField(blank=True, default="")
    neutral_text = models.TextField(blank=True, default="")
    variables_json = models.JSONField(default=dict, blank=True)
    recommended_option = models.CharField(
        max_length=8, choices=Option.choices, default=Option.NEUTRAL
    )
    reason = models.CharField(max_length=255, blank=True, default="")
    selected_option = models.CharField(max_length=8, choices=Option.choices, blank=True, default="")
    modified_variables_json = models.JSONField(default=dict, blank=True)
    final_body = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    generator = models.CharField(max_length=32, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def option_text(self, option):
        return {
            self.Option.ACCEPT: self.accept_text,
            self.Option.REJECT: self.reject_text,
            self.Option.NEUTRAL: self.neutral_text,
        }.get(option, "")

    def as_review_payload(self):
        return {
            "inbound_id": self.inbound_id,
            "status": self.status,
            "options": {
                "accept": self.accept_text,
                "reject": self.reject_text,
                "neutral": self.neutral_text,
            },
            "variables": dict(self.variables_json or {}),
            "recommended_option": self.recommended_option,
            "reason": self.reason,
            "selected_option": self.selected_option,
            "final_body": self.final_body,
            "generator": self.generator,
        }
