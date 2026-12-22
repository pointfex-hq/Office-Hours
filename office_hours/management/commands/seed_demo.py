from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from office_hours.models import Channel, Section
from office_hours.service import ingest


class Command(BaseCommand):
    help = "Add a fictional course to an empty local instructor account."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        try:
            owner = User.objects.select_for_update().get(username=username)
        except User.DoesNotExist:
            raise CommandError("Create the local instructor account first.") from None
        if owner.channel_set.exists() or owner.section_set.exists():
            raise CommandError("Use an empty instructor account.")
        for topic, title, body in [
            ("format", "Report format", "Please submit the team report as one PDF."),
            ("deadline", "Submission deadline", "The deadline is 5 pm Bangladesh time on 24 December 2026."),
            ("style", "Email greeting and closing", "Hello team,|Best, Dr. Sen"),
        ]:
            Section.objects.create(owner=owner, topic=topic, title=title, body=body, state="published")
        for kind, sender, question in [
            ("gmail", "G-01", "What file type should I submit?"),
            ("whatsapp", "W-01", "When is the report due?"),
        ]:
            ch = Channel.objects.create(owner=owner, kind=kind, account="demo-" + kind,
                connected=True, contacts=[sender], topics=["format", "deadline"])
            for n, text in enumerate([question, "Can I submit late?"]):
                ingest(ch.pk, dict(sender_id=sender, conversation_id=f"demo-{n}", flags=[],
                    recipient_ids=[ch.account], provider_message_id=f"sample-{n}",
                    text=text, received_at=timezone.now()))
