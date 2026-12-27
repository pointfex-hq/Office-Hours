"""Provision a channel connection from environment variables.

Convenience for local setups: paste credentials into the gitignored ``.env``
once, run this command, and the connection is created with the credentials
encrypted at rest. Values are never read from the repository and never
written to logs or stdout.

Usage:

    python manage.py provision_channel gmail  --user demo
    python manage.py provision_channel whatsapp --user demo

Gmail reads ``GMAIL_ACCOUNT_ID``, ``GMAIL_CLIENT_ID``, ``GMAIL_CLIENT_SECRET``
and ``GMAIL_REFRESH_TOKEN``. WhatsApp reads ``WHATSAPP_ACCOUNT_ID``,
``WHATSAPP_ACCESS_TOKEN``, ``WHATSAPP_APP_SECRET`` and
``WHATSAPP_VERIFY_TOKEN``.
"""
import json
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from messaging.crypto import encrypt_text
from messaging.models import Channel, ChannelAccount
from messaging.services.automation import persist_automation_script

ENV_MAP = {
    Channel.GMAIL: {
        "account": "GMAIL_ACCOUNT_ID",
        "fields": {
            "client_id": "GMAIL_CLIENT_ID",
            "client_secret": "GMAIL_CLIENT_SECRET",
            "refresh_token": "GMAIL_REFRESH_TOKEN",
        },
    },
    Channel.WHATSAPP: {
        "account": "WHATSAPP_ACCOUNT_ID",
        "fields": {
            "access_token": "WHATSAPP_ACCESS_TOKEN",
            "app_secret": "WHATSAPP_APP_SECRET",
            "verify_token": "WHATSAPP_VERIFY_TOKEN",
        },
    },
}


class Command(BaseCommand):
    help = "Create or update a channel connection from .env credentials."

    def add_arguments(self, parser):
        parser.add_argument("channel", choices=[Channel.GMAIL, Channel.WHATSAPP])
        parser.add_argument("--user", required=True, help="Username or email of the owner")

    def handle(self, *args, **options):
        channel = options["channel"]
        spec = ENV_MAP[channel]
        account_ref = os.getenv(spec["account"], "").strip()
        if not account_ref:
            raise CommandError(f"Set {spec['account']} in the environment (.env)")
        credentials = {}
        missing = []
        for field, env_name in spec["fields"].items():
            value = os.getenv(env_name, "").strip()
            if value:
                credentials[field] = value
            else:
                missing.append(env_name)
        if missing:
            raise CommandError("Missing env vars: " + ", ".join(missing))

        lookup = options["user"]
        user = get_user_model().objects.filter(username=lookup).first() or (
            get_user_model().objects.filter(email__iexact=lookup).first()
        )
        if user is None:
            raise CommandError(f"No user matches '{lookup}'")

        account = ChannelAccount.objects.filter(channel=channel, account_ref=account_ref).first()
        if account is None:
            account = ChannelAccount.objects.create(
                owner=user,
                channel=channel,
                account_ref=account_ref,
                credential_ref="env-provisioned",
                integration_token_hash="",
                mode=ChannelAccount.Mode.REVIEW,
            )
            account.set_integration_token(ChannelAccount.issue_integration_token())
        elif account.owner_id != user.pk:
            raise CommandError("That account belongs to a different user")

        account.credentials_ciphertext = encrypt_text(json.dumps(credentials))
        account.connection_status = "connected"
        account.save(update_fields=["credentials_ciphertext", "connection_status", "updated_at"])
        persist_automation_script(account)

        if os.getenv("AUTOPILOT", "false").strip().lower() in ("true", "1", "yes"):
            from messaging.services import delegation

            delegation.set_allowlist(account, "sender", ["*"], user)
            delegation.set_allowlist(account, "topic", ["*"], user)
            delegation.set_mode(account, "auto_send", user)

        self.stdout.write(
            self.style.SUCCESS(
                f"Provisioned {channel}:{account_ref} for {user.get_username()} "
                f"({len(credentials)} credential fields, encrypted)."
            )
        )
