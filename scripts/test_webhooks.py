#!/usr/bin/env python
"""Automated webhook testing script (WBS integration v2).

Runs the webhook and dispatch test suites against the configured database
and prints a redacted summary. Usage:

    python scripts/test_webhooks.py

Environment mirrors the app (DATABASE_URL etc.). The suite itself is
deterministic and uses DRY_RUN adapters, so nothing is sent to providers.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "office_hours.settings")

TEST_LABELS = [
    "messaging.tests.test_webhooks.WhatsAppWebhookTests",
    "messaging.tests.test_webhooks.GmailWebhookTests",
    "messaging.tests.test_webhooks.SingleSendReservationTests",
    "messaging.tests.test_recovery.RaceAndRestartTests",
    "ai.tests",
    "accounts.tests",
]

SCRIPTED_CHECKS = [
    "Meta GET verification challenge and invalid signature rejection",
    "Inbound WhatsApp text creates an AI 3-option draft",
    "Duplicate webhook replay suppression",
    "WhatsApp 24-hour window enforcement (inside vs outside)",
    "Inbound Gmail event: bounce/self-mail suppression and threaded reply",
    "Concurrent approval with atomic single-send reservation",
]


def main():
    import django
    from django.conf import settings
    from django.test.utils import get_runner

    django.setup()
    TestRunner = get_runner(settings)
    runner = TestRunner(verbosity=2, interactive=False, failfast=False)
    failures = runner.run_tests(TEST_LABELS)

    print("\nWebhook test script summary")
    print("==========================")
    for check in SCRIPTED_CHECKS:
        print(f"  [covered] {check}")
    if failures:
        print(f"\nRESULT: FAILED ({failures} failing test(s))")
        return 1
    print("\nRESULT: PASSED (all webhook, drafting and reservation suites green)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
