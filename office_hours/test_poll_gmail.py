"""Gmail polling bootstrap and incremental history-cursor tests."""
import json
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from messaging.crypto import encrypt_text
from messaging.tests.factories import make_account, make_owner
from office_hours.management.commands import poll_gmail


class GmailPollingTests(TestCase):
    def setUp(self):
        self.account = make_account(make_owner(), channel="gmail", account_ref="owner@example.edu")
        self.account.credentials_ciphertext = encrypt_text(
            json.dumps({
                "client_id": "client-id",
                "client_secret": "client-secret",
                "refresh_token": "refresh-token",
            })
        )
        self.account.save(update_fields=["credentials_ciphertext", "updated_at"])

    @patch("ai.drafting.on_inbound")
    @patch("messaging.services.gmail.ingest_gmail_message")
    @patch("office_hours.management.commands.poll_gmail.fetch_message")
    @patch("office_hours.management.commands.poll_gmail.list_message_ids")
    @patch("office_hours.management.commands.poll_gmail.current_history_id")
    @patch("office_hours.management.commands.poll_gmail.gmail_access_token")
    def test_first_pass_bootstraps_latest_40_and_saves_history_cursor(
        self,
        access_token,
        history_id,
        list_ids,
        fetch_message,
        ingest,
        on_inbound,
    ):
        ids = [f"gmail-{index}" for index in range(40)]
        access_token.return_value = "access-token"
        history_id.return_value = "history-900"
        list_ids.return_value = ids
        fetch_message.side_effect = [{"id": message_id} for message_id in ids]
        ingest.side_effect = [(object(), True)] * len(ids)

        result = poll_gmail.poll_account(self.account)

        self.assertEqual(result, {"scanned": 40, "ingested": 40, "errors": []})
        self.assertEqual(self.account.sync_marker, "history-900")
        self.assertIsNotNone(self.account.last_polled_at)
        self.assertEqual(list_ids.call_args.args, ("access-token", 40))
        self.assertEqual(on_inbound.call_count, 40)

    @patch("ai.drafting.on_inbound")
    @patch("messaging.services.gmail.ingest_gmail_message")
    @patch("office_hours.management.commands.poll_gmail.fetch_message")
    @patch("office_hours.management.commands.poll_gmail.history_message_ids")
    @patch("office_hours.management.commands.poll_gmail.gmail_access_token")
    def test_incremental_pass_fetches_new_history_messages_and_advances_cursor(
        self,
        access_token,
        history,
        fetch_message,
        ingest,
        on_inbound,
    ):
        self.account.sync_marker = "history-900"
        self.account.save(update_fields=["sync_marker"])
        access_token.return_value = "access-token"
        history.return_value = (["gmail-new-1", "gmail-new-2"], "history-902")
        fetch_message.side_effect = [
            {"id": "gmail-new-1", "labelIds": ["INBOX"]},
            {"id": "gmail-new-2", "labelIds": ["SENT"]},
        ]
        ingest.return_value = (object(), True)

        result = poll_gmail.poll_account(self.account)

        self.assertEqual(result, {"scanned": 2, "ingested": 1, "errors": []})
        self.assertEqual(history.call_args.args, ("access-token", "history-900"))
        self.assertEqual(self.account.sync_marker, "history-902")
        self.assertEqual(on_inbound.call_count, 1)

    def test_account_poll_interval_controls_due_checks(self):
        now = timezone.now()
        self.account.poll_interval_seconds = 60
        self.account.last_polled_at = now - timezone.timedelta(seconds=45)
        self.assertFalse(poll_gmail.poll_due(self.account, now=now))
        self.assertTrue(
            poll_gmail.poll_due(
                self.account, now=now + timezone.timedelta(seconds=16)
            )
        )
        self.assertEqual(poll_gmail.worker_sleep_interval([self.account], 120), 60)
        self.assertEqual(poll_gmail.worker_sleep_interval([self.account], 30), 30)

    @patch("office_hours.management.commands.poll_gmail.gmail_get")
    def test_history_pagination_deduplicates_messages(self, gmail_get):
        gmail_get.side_effect = [
            {
                "historyId": "history-902",
                "history": [
                    {"id": "history-901", "messagesAdded": [{"message": {"id": "gmail-1"}}]}
                ],
                "nextPageToken": "page-2",
            },
            {
                "historyId": "history-903",
                "history": [
                    {
                        "id": "history-902",
                        "messagesAdded": [
                            {"message": {"id": "gmail-1"}},
                            {"message": {"id": "gmail-2"}},
                        ],
                    }
                ],
            },
        ]

        ids, cursor = poll_gmail.history_message_ids("access-token", "history-900")

        self.assertEqual(ids, ["gmail-1", "gmail-2"])
        self.assertEqual(cursor, "history-902")
        self.assertEqual(gmail_get.call_count, 2)
