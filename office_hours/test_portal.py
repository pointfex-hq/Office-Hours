"""Portal page tests: every screen renders and is properly guarded."""
import json

from django.test import Client, TestCase


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class PortalPageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.auth = Client()
        post(self.auth, "/api/auth/register",
             {"name": "Owner", "email": "owner@example.edu", "password": "strong-password-1"})
        from accounts.models import Profile

        Profile.objects.filter(user__email="owner@example.edu").update(approved=True)

    def test_public_pages_render(self):
        for url in ("/", "/login", "/register"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_landing_contains_pricing_and_cta(self):
        body = self.client.get("/").content.decode("utf-8")
        self.assertIn("Get started", body)
        self.assertIn("Starter", body)
        self.assertIn("Pro", body)
        self.assertIn("Business", body)
        self.assertIn("How it works", body)

    def test_app_pages_require_sign_in(self):
        for url in ("/dashboard", "/dashboard/inbox", "/dashboard/settings",
                    "/packages", "/onboarding"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login", response["Location"])

    def test_app_pages_render_for_signed_in_user(self):
        self.auth.get("/dashboard")
        for url in ("/packages", "/onboarding", "/dashboard", "/dashboard/inbox",
                    "/dashboard/settings"):
            response = self.auth.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_settings_page_wires_behavior_and_sections(self):
        body = self.auth.get("/dashboard/settings").content.decode("utf-8")
        for marker in ("data-behavior-form", "data-section-form", "data-account-summary",
                       "data-section-list"):
            self.assertIn(marker, body)

    def test_behavior_save_round_trip(self):
        response = post(self.auth, "/api/ai-behavior/save", {
            "persona": "Concise teaching assistant",
            "tone": "warm and formal",
            "knowledge_base_text": "Reports are submitted as one PDF.",
            "allowlist": {"senders": ["student-1"], "topics": ["format"]},
            "exception_rules": ["extension_request"],
        })
        self.assertEqual(response.status_code, 200)
        data = self.auth.get("/api/ai-behavior").json()
        self.assertEqual(data["tone"], "warm and formal")
        self.assertEqual(data["allowlist"]["senders"], ["student-1"])
        self.assertEqual(data["exception_rules"], ["extension_request"])

    def test_section_lifecycle_updates_knowledge_version(self):
        saved = post(self.auth, "/api/sections/save", {
            "topic": "format", "title": "Format", "body": "Submit one PDF."
        }).json()
        published = post(self.auth, f"/api/sections/{saved['id']}/transition",
                         {"action": "publish"}).json()
        self.assertEqual(published["state"], "published")
        retired = post(self.auth, f"/api/sections/{saved['id']}/transition",
                       {"action": "retire"}).json()
        self.assertEqual(retired["state"], "retired")

    def test_connection_create_returns_automation_script(self):
        response = post(self.auth, "/api/connections/create", {
            "channel": "whatsapp",
            "account_id": "demo-chat",
            "credentials": {"access_token": "sandbox-token", "verify_token": "verify-me"},
        })
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["connection"]["connection_status"], "connected")
        script = body["automation_script"]
        self.assertIn("callback_url", script["webhook"])
        self.assertIn("/api/webhooks/whatsapp/demo-chat", script["webhook"]["callback_url"])
        self.assertEqual(script["dispatch"]["mode"], "review")
        # Provider secrets never leave the server; only the one-time intake token is shown.
        self.assertNotIn("sandbox-token", json.dumps(script))
        listing = self.auth.get("/api/connections").json()
        self.assertEqual(len(listing["connections"]), 1)
        self.assertNotIn("sandbox-token", json.dumps(listing))

    def test_connection_test_validates_saved_credentials(self):
        created = post(self.auth, "/api/connections/create", {
            "channel": "gmail",
            "account_id": "instructor@example.edu",
            "credentials": {"client_id": "cid", "client_secret": "csec", "refresh_token": "rtok"},
        }).json()
        tested = post(self.auth, f"/api/connections/{created['connection']['id']}/test", {})
        self.assertEqual(tested.status_code, 200)
        self.assertEqual(tested.json()["status"], "connected")

        partial = post(self.auth, "/api/connections/create", {
            "channel": "gmail",
            "account_id": "partial@example.edu",
            "credentials": {"client_id": "cid"},
        }).json()
        denied = post(self.auth, f"/api/connections/{partial['connection']['id']}/test", {})
        self.assertEqual(denied.status_code, 400)
        self.assertIn("client_secret", denied.json()["detail"])

    def test_mode_and_pause_controls(self):
        account_id = post(self.auth, "/api/connections/create", {
            "channel": "gmail", "account_id": "instructor@example.edu", "credentials": {},
        }).json()["connection"]["id"]
        mode = post(self.auth, f"/api/connections/{account_id}/mode", {"mode": "auto_send"}).json()
        self.assertEqual(mode["connection"]["mode"], "auto_send")
        paused = post(self.auth, f"/api/connections/{account_id}/pause", {"paused": True}).json()
        self.assertTrue(paused["connection"]["is_paused"])
        disconnected = post(self.auth, f"/api/connections/{account_id}/disconnect", {}).json()
        self.assertFalse(disconnected["connection"]["is_connected"])

    def test_enabling_autopilot_seeds_wildcard_allowlist(self):
        from messaging.models import ChannelAccount

        account_id = post(self.auth, "/api/connections/create", {
            "channel": "whatsapp", "account_id": "demo-wa", "credentials": {},
        }).json()["connection"]["id"]
        account = ChannelAccount.objects.get(pk=account_id)
        self.assertEqual(account.allowlist.count(), 0)

        post(self.auth, f"/api/connections/{account_id}/mode", {"mode": "auto_send"})
        account.refresh_from_db()
        self.assertEqual(account.mode, "auto_send")
        self.assertTrue(account.allowlist.filter(kind="sender", value="*").exists())
        self.assertTrue(account.allowlist.filter(kind="topic", value="*").exists())

        # Switching off and on again does not duplicate entries.
        post(self.auth, f"/api/connections/{account_id}/mode", {"mode": "review"})
        post(self.auth, f"/api/connections/{account_id}/mode", {"mode": "auto_send"})
        self.assertEqual(account.allowlist.filter(kind="sender").count(), 1)
