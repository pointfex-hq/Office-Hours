"""Signals keeping Profile in sync with User creation."""
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import AIBehaviorConfig, Profile


@receiver(post_save, sender=get_user_model())
def ensure_profile_and_behavior(sender, instance, created, **kwargs):
    if not created:
        return
    Profile.objects.get_or_create(user=instance)
    AIBehaviorConfig.objects.get_or_create(user=instance)
