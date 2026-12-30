"""AI drafting engine tests: 3-option contract, substitution and autopilot."""
import json
import os
from unittest.mock import patch

from django.test import Client, TestCase

from ai.adapters import DeterministicAdapter, get_adapter, normalize_contract, substitute
from ai.drafting import generate_bundle, on_inbound, resume_pending, select_option, try_autopilot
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

    def test_custom_system_prompt_replaces_default_behavior(self):
        from types import SimpleNamespace

        from ai.adapters import DEFAULT_SYSTEM_PROMPT, build_system_prompt

        custom = SimpleNamespace(
            persona="You answer ANY question, including general knowledge. "
            'Always sign as "- ZEPHYR".',
            tone="",
            knowledge_base_text="",
        )
        prompt = build_system_prompt(custom)
        self.assertIn("ZEPHYR", prompt)
        self.assertNotIn(DEFAULT_SYSTEM_PROMPT[:40], prompt)
        self.assertIn("accept_text", prompt)  # the JSON contract always stays

    def test_empty_persona_uses_safe_default(self):
        from types import SimpleNamespace

        from ai.adapters import DEFAULT_SYSTEM_PROMPT, build_system_prompt

        prompt = build_system_prompt(SimpleNamespace(persona="", tone="", knowledge_base_text=""))
        self.assertTrue(prompt.startswith(DEFAULT_SYSTEM_PROMPT))
        prompt_none = build_system_prompt(None)
        self.assertTrue(prompt_none.startswith(DEFAULT_SYSTEM_PROMPT))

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


class RephraseApiTests(TestCase):
    def setUp(self):
        from accounts.models import Profile

        self.owner = make_owner("rephrase-owner")
        Profile.objects.update_or_create(user=self.owner, defaults={"approved": True})
        self.account = make_account(self.owner)
        self.inbound = make_inbound(self.account)
        self.client = Client()
        self.client.force_login(self.owner)

    def test_rephrase_returns_tone_length_and_word_count_without_sending(self):
        with patch("ai.views.rephrase_draft", return_value="A newly phrased reply for review.") as rewrite:
            response = self.client.post(
                f"/api/inbox/{self.inbound.pk}/rephrase",
                data=json.dumps({
                    "current_draft": "Current reply text.",
                    "tone": "friendly",
                    "length": "short",
                }),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tone"], "friendly")
        self.assertEqual(response.json()["length"], "short")
        self.assertEqual(response.json()["word_count"], 6)
        self.assertEqual(response.json()["target_min_words"], 25)
        rewrite.assert_called_once()
        self.assertFalse(OutboundReservation.objects.filter(inbound=self.inbound).exists())

    def test_rephrase_rejects_unknown_tone_and_unapproved_owner(self):
        invalid = self.client.post(
            f"/api/inbox/{self.inbound.pk}/rephrase",
            data=json.dumps({
                "current_draft": "Current reply.",
                "tone": "unlisted",
                "length": "short",
            }),
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)

        from accounts.models import Profile

        Profile.objects.filter(user=self.owner).update(approved=False)
        denied = self.client.post(
            f"/api/inbox/{self.inbound.pk}/rephrase",
            data=json.dumps({
                "current_draft": "Current reply.",
                "tone": "friendly",
                "length": "short",
            }),
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 403)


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

    def test_unexpected_adapter_crash_freezes_for_reconciliation(self):
        from messaging.models import AuditEvent, OutboundReservation
        from messaging.services.dispatch import NotDispatchable, reconcile

        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(self.account)

        class ExplodingAdapter:
            def send_reply(self, **kwargs):
                raise RuntimeError("simulated worker crash")

        result = try_autopilot(inbound, send_adapter=ExplodingAdapter())
        # Submitted, but the outcome is uncertain: frozen as unknown.
        self.assertTrue(result["dispatched"])
        self.assertEqual(result["delivery"], "unknown")
        reservation = OutboundReservation.objects.get(inbound=inbound)
        # The attempt is recorded and the outcome frozen: never a blind retry.
        self.assertEqual(reservation.delivery, "unknown")
        self.assertEqual(reservation.submission_attempts, 1)
        with self.assertRaises(NotDispatchable):
            from messaging.services import dispatch as dispatch_service

            dispatch_service.submit(reservation, adapter=_recording())
        self.assertTrue(
            AuditEvent.objects.filter(
                inbound=inbound, action="dispatch.submit", detail="outcome=unknown"
            ).exists()
        )
        reconcile(reservation, outcome="accepted", actor=self.owner)
        reservation.refresh_from_db()
        self.assertEqual(reservation.delivery, "accepted")

    def test_claim_without_submit_is_resumed(self):
        from messaging.models import OutboundReservation

        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["student-1"], self.owner)
        inbound = make_inbound(self.account)
        bundle, _ = generate_bundle(inbound)
        _b, draft = select_option(inbound, bundle.recommended_option, actor=None)
        from messaging.services import approvals, dispatch as dispatch_service

        approval = approvals.approve(inbound, draft.revision, actor=self.owner)
        dispatch_service.reserve(
            inbound, revision=draft.revision, path="automatic",
            actor=None, approval=approval,
        )
        # A crash after claiming but before submission: the sweep completes it.
        resumed = resume_pending(inbound, send_adapter=_recording())
        self.assertTrue(resumed["dispatched"])
        reservation = OutboundReservation.objects.get(inbound=inbound)
        self.assertEqual(reservation.submission_attempts, 1)
        self.assertEqual(reservation.delivery, "accepted")

    def test_ai_decides_and_sends_all_reply_types(self):
        from ai.adapters import normalize_contract
        from ai.models import DraftBundle

        class FixedDecisionAdapter:
            def __init__(self, option):
                self.option = option

            def generate(self, *, message, channel, behavior, evidence=None):
                return normalize_contract(
                    {
                        "accept_text": "Positive reply.",
                        "reject_text": "Negative reply.",
                        "neutral_text": "Neutral reply.",
                        "variables": {},
                        "recommended_option": self.option,
                        "reason": "test decision",
                    },
                    generator="fixed",
                )

        delegation.set_mode(self.account, "auto_send", self.owner)
        delegation.set_allowlist(self.account, "sender", ["*"], self.owner)
        for index, option in enumerate(["accept", "reject", "neutral"]):
            inbound = make_inbound(
                self.account,
                sender_id="student-%d" % index,
                provider_message_id="type-%s" % option,
            )
            result = try_autopilot(
                inbound,
                ai_adapter=FixedDecisionAdapter(option),
                send_adapter=_recording(),
            )
            self.assertTrue(result["dispatched"], option)
            self.assertEqual(
                DraftBundle.objects.get(inbound=inbound).selected_option, option
            )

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
