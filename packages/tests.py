"""Package tier listing and activation tests."""
import json

from django.test import Client, TestCase

from accounts.models import Profile
from django.contrib.auth import get_user_model
from packages.models import Package, Subscription


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class PackageTests(TestCase):
    def setUp(self):
        self.client = Client()
        post(self.client, "/api/auth/register",
             {"email": "owner@example.edu", "password": "strong-password-1"})
        user = get_user_model().objects.get(email="owner@example.edu")
        Profile.objects.filter(user=user).update(approved=True)
        # The starter/pro/business tiers are seeded by the packages migrations.

    def test_list_requires_sign_in(self):
        self.assertEqual(Client().get("/api/packages").status_code, 401)

    def test_activation_persists_and_switches(self):
        activated = post(self.client, "/api/packages/activate", {"code": "pro"})
        self.assertEqual(activated.status_code, 201)
        self.assertEqual(activated.json()["subscription"]["package"]["code"], "pro")

        listing = self.client.get("/api/packages").json()
        codes = {pkg["code"] for pkg in listing["packages"]}
        self.assertTrue({"starter", "pro", "business"} <= codes)
        self.assertEqual(listing["active"]["package"]["code"], "pro")

        post(self.client, "/api/packages/activate", {"code": "business"})
        self.assertEqual(
            Subscription.objects.filter(status="active").count(), 1
        )
        self.assertEqual(
            Subscription.objects.get(status="active").package.code, "business"
        )

    def test_seeded_tiers_are_open_during_the_pilot(self):
        for pkg in self.client.get("/api/packages").json()["packages"]:
            self.assertEqual(pkg["channel_limit"], 0, pkg["code"])

    def test_connections_are_unlimited_by_default(self):
        for index, channel in enumerate(["gmail", "whatsapp"]):
            response = post(self.client, "/api/connections/create", {
                "channel": channel,
                "account_id": f"account-{index}",
                "credentials": {},
            })
            self.assertEqual(response.status_code, 201, channel)

    def test_positive_limit_still_enforces(self):
        limited = Package.objects.get(code="starter")
        limited.channel_limit = 1
        limited.save(update_fields=["channel_limit"])
        post(self.client, "/api/packages/activate", {"code": "starter"})
        first = post(self.client, "/api/connections/create", {
            "channel": "gmail", "account_id": "one@example.edu", "credentials": {},
        })
        self.assertEqual(first.status_code, 201)
        second = post(self.client, "/api/connections/create", {
            "channel": "whatsapp", "account_id": "two", "credentials": {},
        })
        self.assertEqual(second.status_code, 409)

    def test_unknown_package_rejected(self):
        response = post(self.client, "/api/packages/activate", {"code": "platinum"})
        self.assertEqual(response.status_code, 400)
