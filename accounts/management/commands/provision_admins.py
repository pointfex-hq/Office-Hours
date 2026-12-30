"""Provision administrator accounts from environment variables.

Reads ``ADMIN_1_EMAIL`` / ``ADMIN_1_PASSWORD`` and ``ADMIN_2_EMAIL`` /
``ADMIN_2_PASSWORD`` and creates or updates those accounts as approved
administrators. Idempotent: existing accounts are promoted and their
password is reset to the configured value, so Dokploy redeployments keep
the two admin accounts in sync.

Usage:

    python manage.py provision_admins
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.models import AIBehaviorConfig, Profile


class Command(BaseCommand):
    help = "Provision up to two administrator accounts from environment variables."

    def handle(self, *args, **options):
        User = get_user_model()
        created = []
        for index in (1, 2):
            email = os.getenv(f"ADMIN_{index}_EMAIL", "").strip().lower()
            password = os.getenv(f"ADMIN_{index}_PASSWORD", "")
            if not email and not password:
                continue
            if not email or not password:
                self.stderr.write(
                    f"Skipping ADMIN_{index}: both email and password must be set."
                )
                continue
            if len(password) < 10:
                raise CommandError(f"ADMIN_{index}_PASSWORD must be at least 10 characters")

            username = email.split("@", 1)[0]
            base, counter = username, 1
            while User.objects.filter(username=username).exclude(email__iexact=email).exists():
                counter += 1
                username = f"{base}{counter}"

            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                user = User.objects.create_user(username=username, email=email, password=password)
            else:
                user.username = username
                user.set_password(password)
                user.save(update_fields=["username", "password"])

            user.is_staff = True
            user.is_active = True
            user.save(update_fields=["is_staff", "is_active"])
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.role = Profile.Role.ADMIN
            profile.approved = True
            profile.save(update_fields=["role", "approved"])
            AIBehaviorConfig.objects.get_or_create(user=user)
            created.append(email)

        if not created:
            raise CommandError("No ADMIN_1_EMAIL/ADMIN_2_EMAIL values were configured")
        self.stdout.write(self.style.SUCCESS("Provisioned administrators: " + ", ".join(created)))
