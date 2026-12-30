"""Seed the package tiers (open pilot limits per PM direction)."""
from django.db import migrations

TIERS = [
    {
        "code": "starter",
        "name": "Starter",
        "price_label": "$0 / pilot",
        "tagline": "For a single course getting started.",
        "channel_limit": 0,
        "order": 1,
        "features_json": [
            "Channel connections (open during the pilot)",
            "3-option AI replies",
            "Review mode and audit log",
        ],
    },
    {
        "code": "pro",
        "name": "Pro",
        "price_label": "$29 / month",
        "tagline": "Both channels with autopilot controls.",
        "channel_limit": 0,
        "order": 2,
        "features_json": [
            "Channel connections (open during the pilot)",
            "Autopilot mode per channel",
            "Editable variables and style guides",
            "Priority delivery receipts",
        ],
    },
    {
        "code": "business",
        "name": "Business",
        "price_label": "$79 / month",
        "tagline": "For teams handling multiple courses.",
        "channel_limit": 0,
        "order": 3,
        "features_json": [
            "Channel connections (open during the pilot)",
            "Team reviewer roles",
            "Retention controls",
            "Operations handover support",
        ],
    },
]


def seed_tiers(apps, schema_editor):
    Package = apps.get_model("packages", "Package")
    for tier in TIERS:
        Package.objects.update_or_create(code=tier["code"], defaults=tier)


def unseed_tiers(apps, schema_editor):
    Package = apps.get_model("packages", "Package")
    Package.objects.filter(code__in=[tier["code"] for tier in TIERS]).delete()


class Migration(migrations.Migration):
    dependencies = [("packages", "0001_initial")]
    operations = [migrations.RunPython(seed_tiers, unseed_tiers)]
