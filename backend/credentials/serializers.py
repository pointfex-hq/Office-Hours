"""Serializers and script generator for channel credentials."""
from django.utils import timezone
from rest_framework import serializers

from .models import AutomationScriptConfig, ConnectionHealth, GmailCredential, WhatsAppCredential


def generate_automation_script_payload(user) -> dict:
    """Synthesize a profile-specific automation script configuration from connected channels."""
    has_wa = hasattr(user, "whatsapp_credential")
    has_gmail = hasattr(user, "gmail_credential")
    return {
        "profile_id": str(user.id),
        "owner_email": user.email,
        "channels": {
            "whatsapp": {
                "enabled": has_wa,
                "phone_number_id": user.whatsapp_credential.phone_number_id if has_wa else None,
                "enforce_24h_window": True,
                "deduplicate": True,
            },
            "gmail": {
                "enabled": has_gmail,
                "email_address": user.gmail_credential.email_address if has_gmail else None,
                "suppress_bounces_and_lists": True,
                "thread_binding": True,
            },
        },
        "pipeline": ["verify_signature", "deduplicate", "normalize", "draft_3_options", "atomic_reserve", "dispatch"],
    }


class WhatsAppCredentialInputSerializer(serializers.Serializer):
    phone_number_id = serializers.CharField(max_length=64)
    business_account_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    access_token = serializers.CharField(write_only=True)
    verify_token = serializers.CharField(write_only=True, required=False, allow_blank=True, default="")
    autopilot_enabled = serializers.BooleanField(required=False, default=False)

    def save_for_user(self, user) -> WhatsAppCredential:
        cred, _ = WhatsAppCredential.objects.get_or_create(
            user=user,
            defaults={"phone_number_id": self.validated_data["phone_number_id"]},
        )
        cred.phone_number_id = self.validated_data["phone_number_id"]
        cred.business_account_id = self.validated_data.get("business_account_id", "")
        cred.set_access_token(self.validated_data["access_token"])
        if self.validated_data.get("verify_token"):
            cred.set_verify_token(self.validated_data["verify_token"])
        cred.autopilot_enabled = self.validated_data.get("autopilot_enabled", False)
        cred.health_status = ConnectionHealth.HEALTHY
        cred.last_verified_at = timezone.now()
        cred.save()
        return cred


class GmailCredentialInputSerializer(serializers.Serializer):
    email_address = serializers.EmailField()
    oauth_refresh_token = serializers.CharField(write_only=True)
    client_id = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    client_secret = serializers.CharField(write_only=True, required=False, allow_blank=True, default="")
    autopilot_enabled = serializers.BooleanField(required=False, default=False)

    def save_for_user(self, user) -> GmailCredential:
        cred, _ = GmailCredential.objects.get_or_create(
            user=user,
            defaults={"email_address": self.validated_data["email_address"].lower()},
        )
        cred.email_address = self.validated_data["email_address"].lower()
        cred.set_refresh_token(self.validated_data["oauth_refresh_token"])
        cred.client_id = self.validated_data.get("client_id", "")
        if self.validated_data.get("client_secret"):
            cred.set_client_secret(self.validated_data["client_secret"])
        cred.autopilot_enabled = self.validated_data.get("autopilot_enabled", False)
        cred.health_status = ConnectionHealth.HEALTHY
        cred.last_verified_at = timezone.now()
        cred.save()
        return cred
