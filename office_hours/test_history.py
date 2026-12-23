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

    def test_history_is_owner_scoped_and_guarded(self):
        self.simulate()
        self.assertEqual(self.client.get("/api/history").status_code, 401)
        other = Client()
        post(other, "/api/auth/register",
             {"email": "other@example.edu", "password": "strong-password-1"})
        self.assertEqual(other.get("/api/history").json()["count"], 0)

    def test_history_page_renders(self):
        response = self.auth.get("/dashboard/history")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Message history", response.content.decode("utf-8"))
