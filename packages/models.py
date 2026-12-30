"""Package tiers and per-user subscriptions."""
from django.conf import settings
from django.db import models


class Package(models.Model):
    """A selectable tier with channel limits and feature flags."""

    class Code(models.TextChoices):
        STARTER = "starter", "Starter"
        PRO = "pro", "Pro"
        BUSINESS = "business", "Business"

    code = models.CharField(max_length=16, choices=Code.choices, unique=True)
    name = models.CharField(max_length=64)
    price_label = models.CharField(max_length=32, blank=True, default="")
    tagline = models.CharField(max_length=160, blank=True, default="")
    channel_limit = models.PositiveIntegerField(
        default=0,
        help_text="Maximum active channel connections. 0 means unlimited.",
    )
    features_json = models.JSONField(default=list, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]

    def as_card(self):
        return {
            "code": self.code,
            "name": self.name,
            "price_label": self.price_label,
            "tagline": self.tagline,
            "channel_limit": self.channel_limit,
            "features": list(self.features_json or []),
        }


class Subscription(models.Model):
    """One user's active or historical package."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions"
    )
    package = models.ForeignKey(Package, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="active"),
                name="one_active_subscription_per_user",
            )
        ]

    def as_summary(self):
        return {
            "status": self.status,
            "activated_at": self.activated_at.isoformat(),
            "package": self.package.as_card(),
        }
