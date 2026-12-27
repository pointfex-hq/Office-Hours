"""Poll a Gmail connection and run new mail through the full pipeline.

Each invocation ingests messages newer than the account's sync marker,
generates the three-option drafts and lets autopilot dispatch eligible
replies. Run it on an interval (cron, task scheduler) or use ``--watch``.

    python manage.py poll_gmail --user demo --watch --interval 120
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from messaging.models import Channel, ChannelAccount


def gmail_access_token(credentials):
    request = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "client_id": credentials.get("client_id", ""),
            "client_secret": credentials.get("client_secret", ""),
            "refresh_token": credentials.get("refresh_token", ""),
            "grant_type": "refresh_token",
        }).encode(),
        method="POST",
    )
    return json.loads(urllib.request.urlopen(request, timeout=15).read().decode())["access_token"]


def list_message_ids(token, after_epoch=None, limit=40):
    params = {"maxResults": str(limit)}
    if after_epoch:
        params["q"] = "in:inbox after:%d" % after_epoch
    else:
        params["q"] = "in:inbox"
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages?" + query,
        headers={"Authorization": "Bearer " + token},
    )
    body = json.loads(urllib.request.urlopen(request, timeout=15).read().decode())
    return [item["id"] for item in body.get("messages", [])]


def fetch_message(token, message_id):
    request = urllib.request.Request(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/"
        + message_id
        + "?format=metadata&metadataHeaders=From&metadataHeaders=To"
        + "&metadataHeaders=Subject&metadataHeaders=Message-ID",
        headers={"Authorization": "Bearer " + token},
    )
    return json.loads(urllib.request.urlopen(request, timeout=15).read().decode())


def poll_account(account, force_recent=False):
    """Run one poll pass for a single Gmail connection.

    With ``force_recent=True`` the sync marker is ignored and the most recent
    40 inbox messages are fetched (new ones ingested, existing ones deduped).

    Returns a dict with ``scanned``, ``ingested`` and ``errors`` keys. Safe to
    call from the CLI or from an on-demand scan endpoint.
    """
    from ai.drafting import on_inbound
    from messaging.crypto import CryptoError, decrypt_text
    from messaging.services import gmail as gmail_service

    try:
        credentials = json.loads(decrypt_text(account.credentials_ciphertext) or "{}")
    except (CryptoError, ValueError):
        return {"scanned": 0, "ingested": 0, "errors": ["no usable credentials"]}
    if not credentials.get("refresh_token"):
        return {"scanned": 0, "ingested": 0, "errors": ["missing refresh token"]}

    token = gmail_access_token(credentials)
    if force_recent:
        message_ids = list_message_ids(token, None, 40)
    else:
        try:
            after_epoch = int(account.sync_marker)
        except (TypeError, ValueError):
            after_epoch = None
        message_ids = list_message_ids(token, after_epoch, 40)
        if not after_epoch and not message_ids:
            message_ids = list_message_ids(token, None, 40)

    ingested = 0
    for message_id in message_ids:
        resource = fetch_message(token, message_id)
        _inbound, created = gmail_service.ingest_gmail_message(resource, account=account)
        if created:
            ingested += 1
            on_inbound(_inbound)

    account.sync_marker = str(int(time.time()))
    account.save(update_fields=["sync_marker"])
    return {"scanned": len(message_ids), "ingested": ingested, "errors": []}


def resume_stuck():
    """Re-attempt claimed work that never reached submission."""
    from ai.drafting import resume_pending
    from messaging.models import OutboundReservation

    stuck = OutboundReservation.objects.filter(
        delivery__in=["not_sent", "queued"], submission_attempts=0
    ).select_related("inbound")[:10]
    for reservation in stuck:
        if reservation.hold_reason:
            continue
        outcome = resume_pending(reservation.inbound)
        if outcome.get("dispatched"):
            return True
    return False


class Command(BaseCommand):
    help = "Poll Gmail connections and run new inbound mail through the pipeline."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Limit to one owner (username or email)")
        parser.add_argument("--watch", action="store_true", help="Keep polling forever")
        parser.add_argument("--interval", type=int, default=120, help="Seconds between polls")

    def handle(self, *args, **options):
        accounts = ChannelAccount.objects.filter(
            channel=Channel.GMAIL, connected=True
        ).select_related("owner")
        if options.get("user"):
            lookup = options["user"]
            accounts = accounts.filter(owner__username=lookup) | accounts.filter(
                owner__email__iexact=lookup
            )
        accounts = list(accounts)
        if not accounts:
            raise CommandError("No connected Gmail accounts match")

        while True:
            totals = {"scanned": 0, "ingested": 0, "errors": []}
            for account in accounts:
                try:
                    result = poll_account(account)
                except Exception as error:  # a poll failure must never kill the loop
                    result = {"scanned": 0, "ingested": 0, "errors": [str(error)]}
                    self.stderr.write(f"[{account.account_ref}] poll failed: {error}")
                totals["scanned"] += result["scanned"]
                totals["ingested"] += result["ingested"]
                totals["errors"].extend(result["errors"])
                line = (
                    "[%s] %s | scanned %d, ingested %d new message(s)"
                    % (
                        account.account_ref,
                        timezone.now().strftime("%H:%M:%S"),
                        result["scanned"],
                        result["ingested"],
                    )
                )
                self.stdout.write(line)
                self.stdout.flush()
                self.stderr.write(line)
                self.stderr.flush()
            try:
                resume_stuck()
            except Exception as error:
                self.stderr.write(f"resume sweep failed: {error}")
            if not options.get("watch"):
                break
            time.sleep(max(30, options["interval"]))
