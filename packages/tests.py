"""Package tier listing and activation tests."""
import json

from django.test import Client, TestCase

from packages.models import Package, Subscription


def post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


class PackageTests(TestCase):
    def setUp(self):
        self.client = Client()
        post(self.client, "/api/auth/register",
             {"email": "owner@example.edu", "password": "strong-password-1"})
        Package.objects.create(code="starter", name="Starter", channel_limit=1, order=1)
        Package.objects.create(code="pro", name="Pro", channel_limit=2, order=2,
                               features_json=["Autopilot mode per channel"])
        Package.objects.create(code="business", name="Business", channel_limit=6, order=3)

    def test_list_requires_sign_in(self):
        self.assertEqual(Client().get("/api/packages").status_code, 401)

    def test_activation_persists_and_switches(self):
        activated = post(self.client, "/api/packages/activate", {"code": "pro"})
        self.assertEqual(activated.status_code, 201)
        self.assertEqual(activated.json()["subscription"]["package"]["code"], "pro")

        listing = self.client.get("/api/packages").json()
        self.assertEqual(len(listing["packages"]), 3)
        self.assertEqual(listing["active"]["package"]["code"], "pro")

        post(self.client, "/api/packages/activate", {"code": "business"})
        self.assertEqual(
            Subscription.objects.filter(status="active").count(), 1
        )
        self.assertEqual(
            Subscription.objects.get(status="active").package.code, "business"
        )

    def test_unknown_package_rejected(self):
        response = post(self.client, "/api/packages/activate", {"code": "platinum"})
        self.assertEqual(response.status_code, 400)
