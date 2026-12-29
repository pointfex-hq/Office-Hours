"""Encrypted credential storage and auto-generated automation script models."""
import uuid

from django.conf import settings
from django.db import models

from .crypto import decrypt_secret, encrypt_secret


class ConnectionHealth(models.TextChoices):
    PENDING = "pending", "Pending Verification"
    HEALTHY = "healthy", "Healthy"
    REVOKED = "revoked", "Revoked / Invalid"
    ERROR = "error", "Connection Error"


class WhatsAppCredential(models.Model):
    """Encrypted WhatsApp Business API credentials for a user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_credential",
    )
    phone_number_id = models.CharField(max_length=64, unique=True, db_index=True)
    business_account_id = models.CharField(max_length=64, blank=True, default="")
    encrypted_access_token = models.TextField()
    encrypted_verify_token = models.TextField(blank=True, default="")
    health_status = models.CharField(
        max_length=20,
        choices=ConnectionHealth.choices,
        default=ConnectionHealth.PENDING,
    )
    autopilot_enabled = models.BooleanField(default=False)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "whatsapp_credentials"

    def set_access_token(self, token: str) -> None:
        self.encrypted_access_token = encrypt_secret(token)

    def get_access_token(self) -> str:
        return decrypt_secret(self.encrypted_access_token)

    def set_verify_token(self, token: str) -> None:
        self.encrypted_verify_token = encrypt_secret(token)

    def get_verify_token(self) -> str:
        return decrypt_secret(self.encrypted_verify_token)

    def __str__(self) -> str:
        return f"WhatsApp({self.phone_number_id}) - {self.user.email}"


class GmailCredential(models.Model):
    """Encrypted Gmail OAuth / App credentials for a user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_credential",
    )
    email_address = models.EmailField(unique=True, db_index=True)
    encrypted_oauth_refresh_token = models.TextField()
    encrypted_client_secret = models.TextField(blank=True, default="")
    client_id = models.CharField(max_length=255, blank=True, default="")
    health_status = models.CharField(
        max_length=20,
        choices=ConnectionHealth.choices,
        default=ConnectionHealth.PENDING,
    )
    autopilot_enabled = models.BooleanField(default=False)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "gmail_credentials"

    def set_refresh_token(self, token: str) -> None:
        self.encrypted_oauth_refresh_token = encrypt_secret(token)

    def get_refresh_token(self) -> str:
        return decrypt_secret(self.encrypted_oauth_refresh_token)

    def set_client_secret(self, secret: str) -> None:
        self.encrypted_client_secret = encrypt_secret(secret)

    def get_client_secret(self) -> str:
        return decrypt_secret(self.encrypted_client_secret)

    def __str__(self) -> str:
        return f"Gmail({self.email_address}) - {self.user.email}"


class AutomationScriptConfig(models.Model):
    """Auto-generated profile-specific automation script payload produced on credential submission."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="automation_script",
    )
    script_version = models.CharField(max_length=20, default="v1.0")
    config_payload = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "automation_script_configs"

    def __str__(self) -> str:
        return f"AutomationScript({self.user.email}, {self.script_version})"
