"""Create an administrator account with approval already granted."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.models import AIBehaviorConfig, Profile


class Command(BaseCommand):
    help = "Create an administrator account (approved and able to use the CMS)."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("password")
        parser.add_argument("--name", default="")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("An account with this email already exists")
        username = email.split("@", 1)[0]
        user = User.objects.create_user(
            username=username, email=email, password=options["password"]
        )
        if options["name"]:
            user.first_name = options["name"]
            user.save(update_fields=["first_name"])
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        profile, _ = Profile.objects.get_or_create(user=user)
        profile.role = Profile.Role.ADMIN
        profile.approved = True
        profile.save(update_fields=["role", "approved"])
        AIBehaviorConfig.objects.get_or_create(user=user)
        self.stdout.write(
            self.style.SUCCESS(
                f"Created administrator {email}. Sign in at /login, then open /cms."
            )
        )
