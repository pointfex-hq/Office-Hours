"""Subscription package tiers and user subscription models."""
import uuid

from django.conf import settings
from django.db import models


class PackageTier(models.Model):
    """Available subscription package plans."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    monthly_price_usd = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    max_channels = models.PositiveIntegerField(default=2)
    autopilot_enabled = models.BooleanField(default=False)
    feature_flags = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "package_tiers"
        ordering = ["monthly_price_usd"]

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"


class UserSubscription(models.Model):
    """Active or historical package subscription for a user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )
    package = models.ForeignKey(
        PackageTier,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    billing_reference = models.CharField(max_length=128, blank=True, default="")
    is_active = models.BooleanField(default=True)
    activated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "user_subscriptions"
        ordering = ["-activated_at"]
        indexes = [
            models.Index(fields=["user", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} -> {self.package.slug} (active={self.is_active})"
