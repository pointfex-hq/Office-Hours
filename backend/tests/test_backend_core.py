"""Comprehensive backend core test suite for Alvi's deliverables (AT-01, AT-02, AT-05, AT-06)."""
from datetime import timedelta
import hashlib
import hmac
import json

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from credentials.models import AutomationScriptConfig, GmailCredential, WhatsAppCredential
from messaging.models import AuditLog, ChannelType, ConversationThread, InboundMessage, MessageDecision
from packages.models import PackageTier
from scripts.mvp_webhook_runner import process_webhook_event

User = get_user_model()


class HealthAndAuthTests(APITestCase):
    """Verify /health and FR-02 / AT-01 (bcrypt + JWT auth)."""

    def test_health_endpoint_returns_200(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["status"], "ok")

    def test_register_uses_bcrypt_and_issues_jwt(self):
        res = self.client.post(
            reverse("auth-register"),
            {"email": "alvi@example.com", "full_name": "Arifur Alvi", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", res.data["tokens"])
        self.assertIn("refresh", res.data["tokens"])

        user = User.objects.get(email="alvi@example.com")
        self.assertTrue(user.password.startswith("bcrypt$"))
        self.assertTrue(user.check_password("StrongPassword123!"))

        # Protected endpoint without token -> 401
        unauth = self.client.get(reverse("auth-me"))
        self.assertEqual(unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        # Protected endpoint with valid JWT -> 200
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['tokens']['access']}")
        me = self.client.get(reverse("auth-me"))
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["email"], "alvi@example.com")

    def test_login_and_refresh_token(self):
        User.objects.create_user(email="login@example.com", password="StrongPassword123!")
        res = self.client.post(
            reverse("auth-login"),
            {"email": "login@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        refresh_token = res.data["tokens"]["refresh"]

        refresh_res = self.client.post(
            reverse("auth-refresh"),
            {"refresh": refresh_token},
            format="json",
        )
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.data)


class PackageAndCredentialTests(APITestCase):
    """Verify package selection and encrypted credential storage + script generation (AT-02)."""

    def setUp(self):
        self.user = User.objects.create_user(email="owner@example.com", password="StrongPassword123!")
        self.client.force_authenticate(user=self.user)
        self.tier = PackageTier.objects.create(
            slug="pro",
            name="Pro Plan",
            monthly_price_usd=29,
            max_channels=2,
            autopilot_enabled=True,
        )

    def test_package_selection_flow(self):
        res = self.client.post(reverse("package-select"), {"package_slug": "pro"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["package"]["slug"], "pro")

        me_res = self.client.get(reverse("package-me"))
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertTrue(me_res.data["is_active"])

    def test_encrypted_credentials_and_auto_script_generation(self):
        wa_res = self.client.post(
            reverse("credentials-whatsapp"),
            {
                "phone_number_id": "1099887766",
                "business_account_id": "waba_123",
                "access_token": "EAAG_secret_wa_token",
                "verify_token": "my_verify_token",
            },
            format="json",
        )
        self.assertEqual(wa_res.status_code, status.HTTP_201_CREATED)

        wa_cred = WhatsAppCredential.objects.get(user=self.user)
        self.assertNotEqual(wa_cred.encrypted_access_token, "EAAG_secret_wa_token")
        self.assertEqual(wa_cred.get_access_token(), "EAAG_secret_wa_token")

        gm_res = self.client.post(
            reverse("credentials-gmail"),
            {
                "email_address": "owner@example.com",
                "oauth_refresh_token": "1//0g_secret_refresh_token",
                "client_id": "google-client-id",
                "client_secret": "google-client-secret",
            },
            format="json",
        )
        self.assertEqual(gm_res.status_code, status.HTTP_201_CREATED)

        gm_cred = GmailCredential.objects.get(user=self.user)
        self.assertNotEqual(gm_cred.encrypted_oauth_refresh_token, "1//0g_secret_refresh_token")
        self.assertEqual(gm_cred.get_refresh_token(), "1//0g_secret_refresh_token")

        script = AutomationScriptConfig.objects.get(user=self.user)
        self.assertTrue(script.config_payload["channels"]["whatsapp"]["enabled"])
        self.assertTrue(script.config_payload["channels"]["gmail"]["enabled"])


@override_settings(
    WHATSAPP_VERIFY_TOKEN="verify_123",
    WHATSAPP_APP_SECRET="wa_secret_abc",
    GMAIL_WEBHOOK_SECRET="gmail_secret_xyz",
)
class WebhookAndAtomicReservationTests(APITestCase):
    """Verify webhooks, deduplication, 24h window, bounce suppression, and atomic reservations."""

    def setUp(self):
        self.user = User.objects.create_user(email="biz@example.com", password="StrongPassword123!")
        self.wa_cred = WhatsAppCredential.objects.create(
            user=self.user,
            phone_number_id="9988776655",
        )
        self.wa_cred.set_access_token("wa_token")
        self.wa_cred.save()

        self.gm_cred = GmailCredential.objects.create(
            user=self.user,
            email_address="biz@example.com",
        )
        self.gm_cred.set_refresh_token("gm_token")
        self.gm_cred.save()

    def _sign_wa(self, body_bytes: bytes) -> str:
        digest = hmac.new(b"wa_secret_abc", body_bytes, hashlib.sha256).hexdigest()
        return f"sha256={digest}"

    def test_whatsapp_verification_challenge(self):
        res = self.client.get(
            reverse("webhook-whatsapp"),
            {"hub.mode": "subscribe", "hub.verify_token": "verify_123", "hub.challenge": "98765"},
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.content.decode(), "98765")

        bad = self.client.get(
            reverse("webhook-whatsapp"),
            {"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "98765"},
        )
        self.assertEqual(bad.status_code, status.HTTP_403_FORBIDDEN)

    def test_whatsapp_signature_dedup_and_24h_window(self):
        payload = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "9988776655"},
                                "messages": [
                                    {
                                        "id": "wamid.HBgLMQ==",
                                        "from": "8801700000000",
                                        "timestamp": str(int(timezone.now().timestamp())),
                                        "type": "text",
                                        "text": {"body": "Hi, are you available tomorrow?"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
        raw = json.dumps(payload).encode("utf-8")

        # Forged signature -> 403
        forged = self.client.post(
            reverse("webhook-whatsapp"),
            data=raw,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256="sha256=deadbeef",
        )
        self.assertEqual(forged.status_code, status.HTTP_403_FORBIDDEN)

        # Valid signature -> 200 & ingested
        ok = self.client.post(
            reverse("webhook-whatsapp"),
            data=raw,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=self._sign_wa(raw),
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertEqual(len(ok.data["ingested"]), 1)

        # Replay same wamid -> deduplicated
        dup = self.client.post(
            reverse("webhook-whatsapp"),
            data=raw,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=self._sign_wa(raw),
        )
        self.assertEqual(dup.status_code, status.HTTP_200_OK)
        self.assertEqual(dup.data["duplicates"], ["wamid.HBgLMQ=="])
        self.assertEqual(InboundMessage.objects.filter(provider_message_id="wamid.HBgLMQ==").count(), 1)

        # Expire 24h window and test atomic dispatch block
        msg = InboundMessage.objects.get(provider_message_id="wamid.HBgLMQ==")
        thread = msg.thread
        thread.last_inbound_at = timezone.now() - timedelta(hours=25)
        thread.save()

        self.client.force_authenticate(user=self.user)
        blocked = self.client.post(
            reverse("messaging-approve", kwargs={"message_id": msg.id}),
            {"selected_option": "accept", "final_body": "Sure, see you!"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)
        self.assertTrue(AuditLog.objects.filter(user=self.user, action="window_blocked").exists())

    def test_gmail_bounce_suppression_thread_binding_and_atomic_reservation(self):
        # 1. Bounce email should be suppressed
        bounce_payload = {
            "recipient_email": "biz@example.com",
            "message_id": "<bounce-1@mail.example>",
            "thread_id": "thr_bounce",
            "sender": "mailer-daemon@googlemail.com",
            "subject": "Delivery Status Notification (Failure)",
            "body": "Address not found",
            "headers": {"Auto-Submitted": "auto-replied"},
        }
        res_bounce = self.client.post(
            reverse("webhook-gmail"),
            data=bounce_payload,
            format="json",
            HTTP_X_GMAIL_WEBHOOK_SECRET="gmail_secret_xyz",
        )
        self.assertEqual(res_bounce.status_code, status.HTTP_200_OK)
        self.assertEqual(res_bounce.data["status"], "suppressed")

        # 2. Normal email should ingest and bind to thread
        normal_payload = {
            "recipient_email": "biz@example.com",
            "message_id": "<msg-101@client.example>",
            "thread_id": "thr_client_101",
            "sender": "client@acme.com",
            "subject": "Meeting Request",
            "body": "Can we meet at 3pm?",
            "headers": {},
        }
        res_ok = self.client.post(
            reverse("webhook-gmail"),
            data=normal_payload,
            format="json",
            HTTP_X_GMAIL_WEBHOOK_SECRET="gmail_secret_xyz",
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data["status"], "ingested")

        msg = InboundMessage.objects.get(provider_message_id="<msg-101@client.example>")
        self.assertEqual(msg.thread.external_thread_id, "thr_client_101")

        # 3. Atomic reservation: first approve succeeds, second returns 409 Conflict
        self.client.force_authenticate(user=self.user)
        approve1 = self.client.post(
            reverse("messaging-approve", kwargs={"message_id": msg.id}),
            {
                "selected_option": "accept",
                "final_body": "Yes, 3pm works.",
                "modified_variables": {"time": "3pm"},
            },
            format="json",
        )
        self.assertEqual(approve1.status_code, status.HTTP_200_OK)
        self.assertEqual(MessageDecision.objects.filter(inbound_message=msg).count(), 1)

        approve2 = self.client.post(
            reverse("messaging-approve", kwargs={"message_id": msg.id}),
            {"selected_option": "reject", "final_body": "Actually no."},
            format="json",
        )
        self.assertEqual(approve2.status_code, status.HTTP_409_CONFLICT)

    def test_mvp_webhook_runner_helper(self):
        result = process_webhook_event(
            "gmail",
            {
                "recipient_email": "biz@example.com",
                "message_id": "<mvp-runner-1@client.example>",
                "thread_id": "thr_mvp_1",
                "sender": "partner@example.org",
                "subject": "MVP Script Test",
                "body": "Testing MVP runner",
            },
        )
        self.assertEqual(result["status"], "ingested")
