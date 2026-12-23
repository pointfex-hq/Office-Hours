"""AI drafting engine tests: 3-option contract, substitution and autopilot."""
import os
from unittest.mock import patch

from django.test import TestCase

from ai.adapters import DeterministicAdapter, get_adapter, normalize_contract, substitute
from ai.drafting import generate_bundle, on_inbound, select_option, try_autopilot
from ai.models import DraftBundle
from messaging.models import OutboundReservation
from messaging.services import delegation
from messaging.tests.factories import make_account, make_inbound, make_owner, publish_knowledge


class AdapterContractTests(TestCase):
    def test_deterministic_adapter_returns_strict_contract(self):
        adapter = DeterministicAdapter()
        result = adapter.generate(
            message="What file type should I submit?",
            channel="gmail",
            behavior=None,
            evidence=["Please submit the team report as one PDF."],
        )
        for key in ("accept_text", "reject_text", "neutral_text", "variables",
                    "recommended_option", "reason", "generator"):
            self.assertIn(key, result)
        self.assertTrue(result["accept_text"])
        self.assertTrue(result["reject_text"])
        self.assertTrue(result["neutral_text"])
        self.assertEqual(set(result["variables"]), {"name", "date", "time", "reason"})
        self.assertIn(result["recommended_option"], {"accept", "reject", "neutral"})
        self.assertTrue(result["reason"])

    def test_exception_requests_recommend_neutral(self):
        result = DeterministicAdapter().generate(
            message="Can I submit late because of travel?",
            channel="whatsapp", behavior=None, evidence=["The deadline is 5 pm."],
        )
        self.assertEqual(result["recommended_option"], "neutral")

    def test_sensitive_requests_recommend_reject(self):
        result = DeterministicAdapter().generate(
            message="Can you change my grades?", channel="gmail", behavior=None, evidence=[]
        )
        self.assertEqual(result["recommended_option"], "reject")

    def test_substitute_fills_variables(self):
        self.assertEqual(substitute("Hi {{name}}, on {{date}}.", {"name": "Ada", "date": "today"}),
                         "Hi Ada, on today.")

    def test_no_api_key_uses_deterministic_fallback(self):
        with patch.dict(os.environ, {"AI_PROVIDER": "openai", "OPENAI_API_KEY": ""}):
            self.assertIsInstance(get_adapter(), DeterministicAdapter)

    def test_normalize_contract_rejects_incomplete_output(self):
        with self.assertRaises(Exception):
            normalize_contract({"accept_text": "only one"}, generator="test")


class DraftBundleTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)

    def test_inbound_creates_bundle_with_three_options(self):
        result = on_inbound(self.inbound)
        self.assertTrue(result["created"])
        bundle = self.inbound.draft_bundle
        self.assertEqual(bundle.status, DraftBundle.Status.PENDING)
        self.assertTrue(all([bundle.accept_text, bundle.reject_text, bundle.neutral_text]))
        payload = bundle.as_review_payload()
        self.assertEqual(set(payload["options"]), {"accept", "reject", "neutral"})

    def test_select_option_builds_final_body_with_edited_variables(self):
        generate_bundle(self.inbound)
        bundle, draft = select_option(
            self.inbound, "accept", variables={"name": "Ada"}, actor=self.owner
        )
        self.assertEqual(bundle.selected_option, "accept")
        self.assertNotIn("{{name}}", bundle.final_body)
        self.assertIn("Ada", bundle.final_body)
        self.assertEqual(draft.revision, 1)

    def test_reselecting_creates_a_new_revision(self):
        generate_bundle(self.inbound)
        select_option(self.inbound, "accept", variables={"name": "Ada"}, actor=self.owner)
        _bundle, draft = select_option(self.inbound, "reject", variables={}, actor=self.owner)
        self.assertEqual(draft.revision, 2)


class AutopilotTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        publish_knowledge(self.owner, "v1")
        self.account = make_account(self.owner)

    def test_review_mode_holds_autopilot(self):
        inbound = make_inbound(self.account)
        result = try_autopilot(inbound)
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["reason"], "review_mode")

    def test_autopilot_dispatches_eligible_message(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(self.account)
        result = try_autopilot(inbound, send_adapter=_recording())
        self.assertTrue(result["dispatched"])
        self.assertEqual(result["delivery"], "accepted")
        self.assertEqual(
            OutboundReservation.objects.get(inbound=inbound).path, "automatic"
        )

    def test_exception_flags_hold_even_on_autopilot(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(self.account, flags=["extension_request"])
        result = try_autopilot(inbound, send_adapter=_recording())
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["reason"], "always_review_exception")

    def test_automated_traffic_is_never_auto_replied(self):
        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["*"], self.owner)
        delegation.set_allowlist(self.account, "topic", ["*"], self.owner)
        for flag in ("bounce", "self", "mailing_list", "automated"):
            inbound = make_inbound(
                self.account,
                sender_id="bot-%s" % flag,
                provider_message_id="auto-%s" % flag,
                flags=[flag],
            )
            result = try_autopilot(inbound, send_adapter=_recording())
            self.assertFalse(result["dispatched"], flag)
            self.assertEqual(result["reason"], "suppressed", flag)


def _recording():
    from messaging.adapters import RecordingAdapter

    return RecordingAdapter(provider_id="auto-1")
