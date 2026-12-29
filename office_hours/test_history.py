"""History API tests: every message shows its reply and outcome."""
import json
from unittest.mock import patch

from django.test import Client, TestCase


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class HistoryTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.auth = Client()
        post(self.auth, "/api/auth/register",
             {"email": "owner@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="owner@example.edu").update(approved=True)
        self.account = post(self.auth, "/api/connections/create", {
            "channel": "gmail", "account_id": "instructor@example.edu", "credentials": {},
        }).json()["connection"]

    def simulate(self, sender="student-1", body="What file type should I submit?"):
        return post(self.auth, "/api/inbox/simulate", {
            "connection": self.account["id"], "sender": sender, "body": body,
        })

    def test_history_shows_message_ai_reply_and_delivery(self):
        self.simulate()
        history = self.auth.get("/api/history").json()
        self.assertEqual(history["count"], 1)
        item = history["items"][0]
        self.assertEqual(item["sender"], "student-1")
        self.assertIn("file type", item["body"])
        self.assertTrue(item["reply"] or item["option"])
        self.assertIn(item["decision"], ("review", "sent", "auto_sent", "held", "suppressed"))
        self.assertIn("generator", item)

    def test_inbox_feed_includes_reply_preview_for_live_queue(self):
        inbound_id = self.simulate().json()["inbound_ids"][0]
        bundle = self.auth.get("/api/inbox/%d/bundle" % inbound_id).json()
        post(self.auth, "/api/inbox/%d/select" % inbound_id,
             {"option": bundle["recommended_option"], "variables": {}})
        feed = self.auth.get("/api/inbox").json()
        item = feed["items"][0]
        self.assertIn("reply", item)
        self.assertTrue(item["reply"])
        self.assertIn("recommended", item)
        self.assertIn("sent_at", item)

    def test_review_dispatch_persists_reply_all_choice(self):
        from messaging.models import OutboundReservation

        inbound_id = self.simulate().json()["inbound_ids"][0]
        bundle = self.auth.get(f"/api/inbox/{inbound_id}/bundle").json()
        selected = post(self.auth, f"/api/inbox/{inbound_id}/select", {
            "option": bundle["recommended_option"],
            "variables": {},
        }).json()
        revision = selected["revision"]
        approved = post(self.auth, f"/api/review/{inbound_id}/approve", {
            "revision": revision,
        })
        self.assertEqual(approved.status_code, 200)
        from messaging.adapters import RecordingAdapter

        with patch(
            "messaging.services.dispatch._default_adapter",
            return_value=RecordingAdapter(),
        ):
            dispatched = post(self.auth, f"/api/dispatch/{inbound_id}", {
                "revision": revision,
                "reply_all": True,
            })
        self.assertEqual(dispatched.status_code, 200)
        self.assertTrue(OutboundReservation.objects.get(inbound_id=inbound_id).reply_all)

    def test_history_is_owner_scoped_and_guarded(self):
        self.simulate()
        # Anonymous users are blocked.
        self.assertEqual(self.client.get("/api/history").status_code, 401)
        other = Client()
        post(other, "/api/auth/register",
             {"email": "other@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="other@example.edu").update(approved=True)
        other_login = post(other, "/api/auth/login",
                           {"email": "other@example.edu", "password": "strong-password-1"})
        other_token = other_login.json()["access"]
        self.assertEqual(
            other.get("/api/history", HTTP_AUTHORIZATION="Bearer " + other_token).json()["count"],
            0,
        )

    def test_history_page_renders(self):
        response = self.auth.get("/dashboard/history")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Message history", response.content.decode("utf-8"))
"""History API tests: every message shows its reply and outcome."""
import json

from django.test import Client, TestCase


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class HistoryTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.auth = Client()
        post(self.auth, "/api/auth/register",
             {"email": "owner@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="owner@example.edu").update(approved=True)
        self.account = post(self.auth, "/api/connections/create", {
            "channel": "gmail", "account_id": "instructor@example.edu", "credentials": {},
        }).json()["connection"]

    def simulate(self, sender="student-1", body="What file type should I submit?"):
        return post(self.auth, "/api/inbox/simulate", {
            "connection": self.account["id"], "sender": sender, "body": body,
        })

    def test_history_shows_message_ai_reply_and_delivery(self):
        self.simulate()
        history = self.auth.get("/api/history").json()
        self.assertEqual(history["count"], 1)
        item = history["items"][0]
        self.assertEqual(item["sender"], "student-1")
        self.assertIn("file type", item["body"])
        self.assertTrue(item["reply"] or item["option"])
        self.assertIn(item["decision"], ("review", "sent", "auto_sent", "held", "suppressed"))
        self.assertIn("generator", item)

    def test_inbox_feed_includes_reply_preview_for_live_queue(self):
        inbound_id = self.simulate().json()["inbound_ids"][0]
        bundle = self.auth.get("/api/inbox/%d/bundle" % inbound_id).json()
        post(self.auth, "/api/inbox/%d/select" % inbound_id,
             {"option": bundle["recommended_option"], "variables": {}})
        feed = self.auth.get("/api/inbox").json()
        item = feed["items"][0]
        self.assertIn("reply", item)
        self.assertTrue(item["reply"])
        self.assertIn("recommended", item)
        self.assertIn("sent_at", item)

    def test_history_is_owner_scoped_and_guarded(self):
        self.simulate()
        # Anonymous users are blocked.
        self.assertEqual(self.client.get("/api/history").status_code, 401)
        other = Client()
        post(other, "/api/auth/register",
             {"email": "other@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="other@example.edu").update(approved=True)
        other_login = post(other, "/api/auth/login",
                           {"email": "other@example.edu", "password": "strong-password-1"})
        other_token = other_login.json()["access"]
        self.assertEqual(
            other.get("/api/history", HTTP_AUTHORIZATION="Bearer " + other_token).json()["count"],
            0,
        )

    def test_history_page_renders(self):
        response = self.auth.get("/dashboard/history")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Message history", response.content.decode("utf-8"))


class ScanInboxTests(TestCase):
    """The Refresh & scan inbox button: POST accepted, GET rejected."""

    def setUp(self):
        self.auth = Client()
        post(self.auth, "/api/auth/register",
             {"email": "scan@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="scan@example.edu").update(approved=True)
        post(self.auth, "/api/connections/create", {
            "channel": "gmail", "account_id": "scan@example.edu",
            "credentials": {"client_id": "a", "client_secret": "b", "refresh_token": "c"},
        })

    def test_scan_endpoint_requires_post(self):
        self.assertEqual(self.auth.get("/api/inbox/scan").status_code, 405)

    def test_scan_endpoint_forces_recent_fetch(self):
        from unittest.mock import patch

        with patch(
            "office_hours.management.commands.poll_gmail.poll_account",
            return_value={"scanned": 40, "ingested": 2, "errors": []},
        ) as mocked:
            response = self.auth.post(
                "/api/inbox/scan", data="{}", content_type="application/json"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["scanned"], 40)
        self.assertEqual(response.json()["ingested"], 2)
        _account, force_recent = mocked.call_args[0][0], mocked.call_args[1].get("force_recent")
        self.assertTrue(force_recent)
