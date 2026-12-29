"""Poll a Gmail connection and run new mail through the full pipeline.

The first pass fetches the latest 40 inbox messages. Later passes use Gmail
History IDs so newly added messages are fetched without relying on a
wall-clock cutoff. The watcher re-reads active accounts every pass.

    python manage.py poll_gmail --watch --interval 15
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from django.core.management.base import BaseCommand
from django.utils import timezone

from messaging.models import Channel, ChannelAccount


class GmailApiError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Gmail API returned HTTP {status}")


def gmail_get(token, url):
    request = urllib.request.Request(
        url, headers={"Authorization": "Bearer " + token}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        raise GmailApiError(error.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise GmailApiError(0) from None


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
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode())["access_token"]
    except urllib.error.HTTPError as error:
        raise GmailApiError(error.code) from None
    except (urllib.error.URLError, TimeoutError, OSError, KeyError, ValueError):
        raise GmailApiError(0) from None


def list_message_ids(token, limit=40):
    params = {"maxResults": str(limit), "q": "in:inbox"}
    query = urllib.parse.urlencode(params)
    body = gmail_get(
        token, "https://gmail.googleapis.com/gmail/v1/users/me/messages?" + query
    )
    return [item["id"] for item in body.get("messages", []) if item.get("id")]


def current_history_id(token):
    profile = gmail_get(
        token, "https://gmail.googleapis.com/gmail/v1/users/me/profile"
    )
    return str(profile.get("historyId") or "")


def history_message_ids(token, start_history_id):
    """Return new message IDs and the latest safe cursor across all pages."""
    base_url = "https://gmail.googleapis.com/gmail/v1/users/me/history"
    params = {
        "startHistoryId": str(start_history_id),
        "historyTypes": "messageAdded",
        "maxResults": "500",
    }
    message_ids = []
    seen = set()
    latest_history_id = ""
    page_token = ""
    while True:
        query = dict(params)
        if page_token:
            query["pageToken"] = page_token
        body = gmail_get(token, base_url + "?" + urllib.parse.urlencode(query))
        if not latest_history_id:
            # Use the first page's high-water mark. Later pages belong to that
            # same snapshot; using their newer current historyId could skip
            # mail appended while pagination is in progress.
            latest_history_id = str(body.get("historyId") or start_history_id)
        for history in body.get("history", []) or []:
            for addition in history.get("messagesAdded", []) or []:
                message_id = (addition.get("message") or {}).get("id")
                if message_id and message_id not in seen:
                    seen.add(message_id)
                    message_ids.append(message_id)
        page_token = body.get("nextPageToken") or ""
        if not page_token:
            return message_ids, latest_history_id


def fetch_message(token, message_id):
    request = urllib.request.Request(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/"
        + message_id
        + "?format=metadata&metadataHeaders=From&metadataHeaders=To"
        + "&metadataHeaders=Subject&metadataHeaders=Message-ID",
        headers={"Authorization": "Bearer " + token},
    )
    return json.loads(urllib.request.urlopen(request, timeout=15).read().decode())


def poll_due(account, *, now=None):
    """Whether this owner's Gmail connection has reached its poll interval."""
    if account.last_polled_at is None:
        return True
    now = now or timezone.now()
    interval = max(15, min(300, int(account.poll_interval_seconds or 15)))
    return now - account.last_polled_at >= timezone.timedelta(seconds=interval)


def worker_sleep_interval(accounts, configured_interval):
    """Wake at least as often as the shortest configured account schedule."""
    interval = max(5, int(configured_interval))
    account_intervals = [
        max(15, min(300, int(account.poll_interval_seconds or 15)))
        for account in accounts
    ]
    return min(interval, min(account_intervals)) if account_intervals else interval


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
    if not isinstance(credentials, dict) or not all(
        credentials.get(key) for key in ("client_id", "client_secret", "refresh_token")
    ):
        return {"scanned": 0, "ingested": 0, "errors": ["missing Gmail OAuth credentials"]}

    token = gmail_access_token(credentials)
    marker = str(account.sync_marker or "")
    if force_recent or not marker:
        # Capture the cursor before listing. Any mail arriving during bootstrap
        # has a higher history ID and is picked up on the next incremental pass.
        new_marker = current_history_id(token)
        message_ids = list_message_ids(token, 40)
    else:
        try:
            message_ids, new_marker = history_message_ids(token, marker)
        except GmailApiError as error:
            if error.status != 404:
                return {
                    "scanned": 0,
                    "ingested": 0,
                    "errors": [f"Gmail history request failed (HTTP {error.status or 'network'})."],
                }
            # Gmail expires old history cursors. Re-bootstrap safely and move
            # to a current cursor instead of silently skipping future mail.
            new_marker = current_history_id(token)
            message_ids = list_message_ids(token, 40)

    ingested = 0
    for message_id in message_ids:
        resource = fetch_message(token, message_id)
        labels = resource.get("labelIds")
        if labels is not None and "INBOX" not in labels:
            continue
        inbound, created = gmail_service.ingest_gmail_message(resource, account=account)
        if created:
            ingested += 1
        if created or not hasattr(inbound, "draft_bundle"):
            on_inbound(inbound)

    account.sync_marker = new_marker
    account.last_polled_at = timezone.now()
    account.save(update_fields=["sync_marker", "last_polled_at"])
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
        parser.add_argument("--interval", type=int, default=15, help="Seconds between polls")

    def handle(self, *args, **options):
        while True:
            accounts = ChannelAccount.objects.filter(
                channel=Channel.GMAIL,
                connected=True,
                connection_status="connected",
            ).select_related("owner")
            if options.get("user"):
                lookup = options["user"]
                accounts = accounts.filter(owner__username=lookup) | accounts.filter(
                    owner__email__iexact=lookup
                )
            accounts = list(accounts)
            totals = {"scanned": 0, "ingested": 0, "errors": []}
            for account in accounts:
                if not poll_due(account):
                    continue
                try:
                    result = poll_account(account)
                except Exception as error:  # a poll failure must never kill the loop
                    result = {
                        "scanned": 0,
                        "ingested": 0,
                        "errors": [f"poll failed ({type(error).__name__})"],
                    }
                    self.stderr.write(
                        f"[{account.account_ref}] poll failed ({type(error).__name__})"
                    )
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
            time.sleep(worker_sleep_interval(accounts, options["interval"]))
