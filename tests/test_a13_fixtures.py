import json
import unittest
from pathlib import Path


class A13FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "fixtures" / "a13" / "paired_messages.json"
        bundle = json.loads(path.read_text(encoding="utf-8"))
        cls.evidence = bundle["evidence"]
        cls.cases = bundle["cases"]

    def test_review_items_match_inbound_and_known_evidence(self):
        for name, case in self.cases.items():
            with self.subTest(case=name):
                inbound = case["intake"]
                review = case["review"]
                self.assertEqual(review["provider_message_id"], inbound["provider_message_id"])
                self.assertEqual(review["recipient_id"], inbound["sender_id"])
                self.assertEqual(review["decision"], "review")
                self.assertEqual(review["delivery"], "not_sent")
                self.assertGreater(review["revision"], 0)
                self.assertLessEqual(set(review["evidence_ids"]), set(self.evidence))

    def test_routine_pair_uses_separate_channels_and_the_same_evidence(self):
        gmail = self.cases["gmail_format"]
        whatsapp = self.cases["whatsapp_format"]
        self.assertEqual(gmail["intake"]["channel"], "gmail")
        self.assertEqual(whatsapp["intake"]["channel"], "whatsapp")
        self.assertEqual(gmail["intake"]["sender_id"], whatsapp["intake"]["sender_id"])
        self.assertNotEqual(gmail["intake"]["account_id"], whatsapp["intake"]["account_id"])
        self.assertNotEqual(
            gmail["intake"]["conversation_id"], whatsapp["intake"]["conversation_id"]
        )
        self.assertNotEqual(gmail["review"]["inbound_id"], whatsapp["review"]["inbound_id"])
        self.assertEqual(gmail["review"]["evidence_ids"], ["format-v2"])
        self.assertEqual(whatsapp["review"]["evidence_ids"], ["format-v2"])
        self.assertIn("PDF", gmail["review"]["draft"])
        self.assertIn("PDF", whatsapp["review"]["draft"])
        self.assertLess(len(whatsapp["review"]["draft"]), len(gmail["review"]["draft"]))

    def test_personal_and_mixed_requests_have_no_draft_or_receipt(self):
        expected_reasons = {
            "whatsapp_extension": "extension_request",
            "gmail_format_and_extension": "mixed_intent",
        }
        for name, reason in expected_reasons.items():
            with self.subTest(case=name):
                case = self.cases[name]
                self.assertEqual(case["review"]["reason"], reason)
                self.assertIsNone(case["review"]["draft"])
                self.assertEqual(case["receipts"], [])
        self.assertEqual(
            self.cases["gmail_format_and_extension"]["review"]["evidence_ids"], ["format-v2"]
        )

    def test_receipt_histories_use_one_reservation_per_review_revision(self):
        expected_states = {
            "gmail_format": ["queued", "accepted", "delivered"],
            "whatsapp_format": ["queued", "unknown"],
            "whatsapp_failed": ["queued", "failed"],
        }
        reservations = set()
        for name, states in expected_states.items():
            with self.subTest(case=name):
                case = self.cases[name]
                receipts = case["receipts"]
                self.assertEqual([receipt["delivery"] for receipt in receipts], states)
                reservation = receipts[0]["reservation_id"]
                self.assertNotIn(reservation, reservations)
                reservations.add(reservation)
                self.assertIsNone(receipts[0]["outbound_id"])
                for receipt in receipts:
                    self.assertEqual(receipt["reservation_id"], reservation)
                    self.assertEqual(receipt["inbound_id"], case["review"]["inbound_id"])
                    self.assertEqual(receipt["revision"], case["review"]["revision"])

        accepted, delivered = self.cases["gmail_format"]["receipts"][1:]
        self.assertTrue(accepted["outbound_id"])
        self.assertEqual(delivered["outbound_id"], accepted["outbound_id"])
        self.assertIsNone(self.cases["whatsapp_format"]["receipts"][-1]["outbound_id"])


if __name__ == "__main__":
    unittest.main()
