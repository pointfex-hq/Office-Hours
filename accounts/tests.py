"""Authentication tests: bcrypt hashing, JWT sessions and route guards."""
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from accounts.models import AIBehaviorConfig, Profile
from accounts.tokens import TokenError, issue_token_pair, user_from_token


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class RegistrationTests(TestCase):
    def test_register_creates_profile_behavior_and_tokens(self):
        response = post(
            Client(),
            "/api/auth/register",
            {"name": "Dr. Sen", "email": "owner@example.edu", "password": "strong-password-1"},
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertIn("access", body)
        self.assertIn("refresh", body)
        self.assertEqual(body["user"]["role"], "owner")
        user = get_user_model().objects.get(email="owner@example.edu")
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertTrue(AIBehaviorConfig.objects.filter(user=user).exists())

    def test_password_hashed_with_bcrypt(self):
        post(Client(), "/api/auth/register",
             {"email": "bcrypt@example.edu", "password": "strong-password-1"})
        user = get_user_model().objects.get(email="bcrypt@example.edu")
        self.assertTrue(user.password.startswith("bcrypt_sha256$") or user.password.startswith("$2"))
        self.assertNotIn("strong-password-1", user.password)

    def test_weak_password_and_duplicate_email_rejected(self):
        client = Client()
        weak = post(client, "/api/auth/register", {"email": "weak@example.edu", "password": "short"})
        self.assertEqual(weak.status_code, 400)
        post(client, "/api/auth/register", {"email": "taken@example.edu", "password": "strong-password-1"})
        duplicate = post(client, "/api/auth/register",
                         {"email": "taken@example.edu", "password": "strong-password-2"})
        self.assertEqual(duplicate.status_code, 409)


class SessionTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.creds = {"email": "owner@example.edu", "password": "strong-password-1"}
        post(self.client, "/api/auth/register",
             {"name": "Owner", **self.creds})

    def test_login_returns_jwt_pair(self):
        response = post(self.client, "/api/auth/login", self.creds)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["access"])
        self.assertTrue(body["refresh"])
        self.assertEqual(body["token_type"], "Bearer")

    def test_wrong_password_is_rejected(self):
        response = post(self.client, "/api/auth/login",
                        {"email": self.creds["email"], "password": "wrong-password-1"})
        self.assertEqual(response.status_code, 401)

    def test_bearer_token_authenticates_api_calls(self):
        tokens = post(self.client, "/api/auth/login", self.creds).json()
        client = Client()
        response = client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], self.creds["email"])

    def test_refresh_rotates_tokens(self):
        tokens = post(self.client, "/api/auth/login", self.creds).json()
        refreshed = post(Client(), "/api/auth/refresh", {"refresh": tokens["refresh"]})
        self.assertEqual(refreshed.status_code, 200)
        self.assertTrue(refreshed.json()["access"])

    def test_tampered_token_is_rejected(self):
        with self.assertRaises(TokenError):
            user_from_token("not.a.valid.token")
        response = Client().get("/api/auth/me", HTTP_AUTHORIZATION="Bearer not.a.valid.token")
        self.assertEqual(response.status_code, 401)

    def test_protected_pages_redirect_and_apis_guard(self):
        anonymous = Client()
        self.assertEqual(anonymous.get("/dashboard").status_code, 302)
        self.assertIn("/login", anonymous.get("/dashboard")["Location"])
        self.assertEqual(anonymous.get("/api/inbox").status_code, 401)
        self.assertEqual(anonymous.get("/api/connections").status_code, 401)

    def test_token_pair_round_trip(self):
        user = get_user_model().objects.get(email=self.creds["email"])
        pair = issue_token_pair(user)
        self.assertEqual(user_from_token(pair["access"]).pk, user.pk)
        self.assertEqual(user_from_token(pair["refresh"], expected_type="refresh").pk, user.pk)


class AdminApprovalTests(TestCase):
    """New accounts wait for an administrator before using the service."""

    def setUp(self):
        self.owner_client = Client()
        self.admin_client = Client()
        post(self.owner_client, "/api/auth/register",
             {"email": "pending@example.edu", "password": "strong-password-1"})
        self.pending_id = get_user_model().objects.get(
            email="pending@example.edu"
        ).pk
        admin = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.edu", password="admin-password-1"
        )
        from accounts.models import Profile

        profile, _ = Profile.objects.get_or_create(user=admin)
        profile.role = Profile.Role.ADMIN
        profile.approved = True
        profile.save(update_fields=["role", "approved"])
        post(self.admin_client, "/api/auth/login",
             {"email": "admin@example.edu", "password": "admin-password-1"})

    def test_unapproved_user_cannot_use_protected_endpoints(self):
        owner_login = post(self.owner_client, "/api/auth/login",
                           {"email": "pending@example.edu", "password": "strong-password-1"})
        token = owner_login.json()["access"]
        self.assertEqual(
            self.owner_client.get("/api/inbox", HTTP_AUTHORIZATION="Bearer " + token).status_code,
            403,
        )
        self.assertEqual(
            self.owner_client.get("/api/connections", HTTP_AUTHORIZATION="Bearer " + token).status_code,
            403,
        )

    def test_admin_can_approve_and_revoke(self):
        listing = self.admin_client.get("/api/cms/users")
        self.assertEqual(listing.status_code, 200)
        self.assertIn("pending@example.edu", listing.content.decode("utf-8"))

        approve = self.admin_client.post(
            f"/api/cms/users/{self.pending_id}/approve", data="{}",
            content_type="application/json",
        )
        self.assertEqual(approve.status_code, 200)
        self.assertTrue(approve.json()["approved"])

        owner_login = post(self.owner_client, "/api/auth/login",
                           {"email": "pending@example.edu", "password": "strong-password-1"})
        token = owner_login.json()["access"]
        self.assertEqual(
            self.owner_client.get("/api/inbox", HTTP_AUTHORIZATION="Bearer " + token).status_code,
            200,
        )

        revoke = self.admin_client.post(
            f"/api/cms/users/{self.pending_id}/revoke", data="{}",
            content_type="application/json",
        )
        self.assertEqual(revoke.status_code, 200)
        self.assertFalse(revoke.json()["approved"])

    def test_cms_is_admin_only(self):
        owner_login = post(self.owner_client, "/api/auth/login",
                           {"email": "pending@example.edu", "password": "strong-password-1"})
        token = owner_login.json()["access"]
        self.assertEqual(
            self.owner_client.get("/api/cms/users", HTTP_AUTHORIZATION="Bearer " + token).status_code,
            403,
        )
