"""Serializers for package tiers and user subscriptions."""
from rest_framework import serializers

from .models import PackageTier, UserSubscription


class PackageTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = PackageTier
        fields = [
            "id",
            "slug",
            "name",
            "monthly_price_usd",
            "max_channels",
            "autopilot_enabled",
            "feature_flags",
        ]


class UserSubscriptionSerializer(serializers.ModelSerializer):
    package = PackageTierSerializer(read_only=True)

    class Meta:
        model = UserSubscription
        fields = ["id", "package", "billing_reference", "is_active", "activated_at"]


class SelectPackageSerializer(serializers.Serializer):
    package_slug = serializers.SlugField()
    billing_reference = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")

    def validate_package_slug(self, value: str) -> PackageTier:
        try:
            return PackageTier.objects.get(slug=value, is_active=True)
        except PackageTier.DoesNotExist as exc:
            raise serializers.ValidationError("Selected package tier does not exist.") from exc
