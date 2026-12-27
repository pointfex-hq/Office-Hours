"""Account records: profile roles and AI behavior configuration."""
from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Per-user account metadata (role, approval and onboarding state)."""

    class Role(models.TextChoices):
        OWNER = "owner", "Instructor owner"
        ASSISTANT = "assistant", "Assistant reviewer"
        ADMIN = "admin", "Administrator"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.OWNER)
    approved = models.BooleanField(
        default=True,
        help_text="Whether the user may use the service. API registration sets this to False until an admin approves.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def role_or_default(self):
        return self.role or self.Role.OWNER

    @property
    def is_approved(self):
        if self.user.is_superuser or self.user.is_staff:
            return True
        return bool(self.approved)


class AIBehaviorConfig(models.Model):
    """Editable AI persona, tone, knowledge and safety rules (FR-03, FR-04)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_behavior",
    )
    persona = models.TextField(
        blank=True,
        default="",
        help_text="System behavior for the drafting assistant.",
    )
    tone = models.CharField(
        max_length=64,
        blank=True,
        default="clear and friendly",
        help_text="Tone guidance applied to every generated option.",
    )
    knowledge_base_text = models.TextField(
        blank=True,
        default="",
        help_text="Published facts the assistant may cite when answering.",
    )
    allowlist_json = models.JSONField(
        default=dict,
        blank=True,
        help_text='{"senders": [...], "topics": [...]} eligible for autopilot.',
    )
    exception_rules_json = models.JSONField(
        default=list,
        blank=True,
        help_text="Always-review rules, e.g. ['extension_request', 'human_request'].",
    )
    updated_at = models.DateTimeField(auto_now_add=True)

    def effective_allowlist(self):
        data = self.allowlist_json or {}
        return {
            "senders": list(data.get("senders", [])),
            "topics": list(data.get("topics", [])),
        }

    def effective_exceptions(self):
        return [str(rule) for rule in (self.exception_rules_json or [])]


class SystemSettings(models.Model):
    """Singleton holding platform-wide switches (admin-controlled)."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    autopilot_master_enabled = models.BooleanField(
        default=True,
        help_text="Master switch for autopilot. When off, no channel auto-sends.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "system settings"

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
