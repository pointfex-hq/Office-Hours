from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.timezone import now
from office_hours.models import Channel, Event, Message, Reservation


class Command(BaseCommand):
    help = "Clear expired content and remove old audit records."

    @transaction.atomic
    def handle(self, **options):
        list(Channel.objects.order_by("pk").select_for_update().values_list("pk", flat=True))
        stamp = now()
        old = Message.objects.filter(created__lte=stamp - timedelta(days=30))
        Reservation.objects.filter(message__in=old, state="queued").update(state="cancelled")
        old.update(body="", draft="", status="expired")
        Event.objects.filter(created__lte=stamp - timedelta(days=90)).delete()
