from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse


class ReadinessTests(TestCase):
    def test_probe_queries_postgres_and_disables_caching(self):
        with self.assertNumQueries(1):
            result = self.client.get(reverse("readiness"))
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result["Cache-Control"])
        self.assertEqual(result.json()["status"], "ready")

    def test_no_database_details_on_failure(self):
        with patch("office_hours.urls.connection.cursor", side_effect=OperationalError("internal details")):
            result = self.client.get("/health")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.json(), {"status": "unavailable"})

    def test_probe_rejects_mutations(self):
        self.assertEqual(self.client.post("/health").status_code, 405)
