from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import AIBehaviorConfig, Profile
from messaging.models import KnowledgeState
from messaging.services import delegation
from office_hours.models import Section
from office_hours.views import DEMO_REF, simulate_intake


class Command(BaseCommand):
    help = "Seed a disposable local database with fictional course and messages."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        owner = get_user_model().objects.filter(username=username).first()
        if owner is None or owner.channel_accounts.exists() or owner.section_set.exists():
            raise CommandError("Create an empty local instructor account first.")
        profile, _ = Profile.objects.get_or_create(user=owner)
        profile.role = Profile.Role.ADMIN
        profile.approved = True
        profile.save(update_fields=["role", "approved"])
        AIBehaviorConfig.objects.get_or_create(user=owner)
        for topic, title, body in (
            ("format", "Report format", "Please submit the team report as one PDF."),
            ("deadline", "Submission deadline", "The deadline is 5 pm Bangladesh time on 24 December 2026."),
            ("style", "Email greeting and closing", "Hello team,|Best, Dr. Sen"),
        ):
            Section.objects.create(owner=owner, topic=topic, title=title, body=body, state="published")
        KnowledgeState.objects.create(owner=owner, current_version="demo-initial")
        for kind, prefix, question in (
            ("gmail", "G", "What file type should I submit?"),
            ("whatsapp", "W", "When is the report due?"),
        ):
            account = delegation.register_channel(owner, kind, "demo-" + kind, credential_ref=DEMO_REF)
            delegation.set_allowlist(account, "sender", [f"{prefix}-01", f"{prefix}-02"], owner)
            delegation.set_allowlist(account, "topic", ["format", "deadline"], owner)
            simulate_intake(account, f"{prefix}-01", question)
            simulate_intake(account, f"{prefix}-02", "Can I submit late?")
