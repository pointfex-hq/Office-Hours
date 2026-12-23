"""Auto-generated automation script compiler (onboarding deliverable).

When a user saves valid channel credentials the platform compiles a
profile-specific automation configuration: the exact webhook callback URL to
paste into the provider console, the events to subscribe, and the dispatch
profile. The JSON is persisted on the channel connection and returned to the
frontend for one-click copy.
"""
import json
from urllib.parse import urljoin

from django.conf import settings
from django.utils import timezone


def public_base_url():
    return (getattr(settings, "PUBLIC_BASE_URL", "") or "").rstrip("/")


def compile_automation_script(account, *, raw_token=None):
    """Build the webhook/automation configuration for one connection."""
    base = public_base_url()
    if account.channel == "whatsapp":
        webhook_url = f"{base}/api/webhooks/whatsapp/{account.account_ref}"
        events = ["messages", "message_template_status_update"]
        notes = [
            "Paste the Callback URL and Verify Token into the Meta App dashboard.",
            "Subscribe the app to the 'messages' webhook field.",
            "Free-form replies are blocked outside the 24-hour service window.",
        ]
    else:
        webhook_url = f"{base}/api/webhooks/gmail/{account.account_ref}"
        events = ["gmail.push", "gmail.sync"]
        notes = [
            "Register the Callback URL as a Pub/Sub push endpoint for the mailbox.",
            "Polling workflows may call the sync endpoint with a Gmail message resource.",
            "Replies are threaded with In-Reply-To and References headers.",
        ]
    script = {
        "version": 1,
        "channel": account.channel,
        "account_id": account.account_ref,
        "generated_at": timezone.now().isoformat(),
        "webhook": {
            "callback_url": webhook_url,
            "verify_token_ref": f"channel-connection:{account.pk}:verify_token",
            "signature_header": "X-Hub-Signature-256" if account.channel == "whatsapp" else "Authorization",
            "events": events,
        },
        "dispatch": {
            "mode": account.mode,
            "dry_run": account.dry_run,
            "reservation": "one durable claim per inbound message",
            "service_window_hours": 24 if account.channel == "whatsapp" else None,
        },
        "notes": notes,
    }
    if raw_token:
        script["intake_token"] = raw_token
        script["intake_endpoint"] = f"{base}/api/intake/inbound"
    return script


def persist_automation_script(account, *, raw_token=None):
    """Persist the script without secrets; return it including the one-time token."""
    script = compile_automation_script(account, raw_token=raw_token)
    stored = dict(script)
    if raw_token:
        stored = json.loads(json.dumps(stored))
        stored.pop("intake_token", None)
        stored["intake_token_note"] = "Shown once at generation time; only its digest is stored."
    account.automation_script_json = stored
    account.save(update_fields=["automation_script_json", "updated_at"])
    return script
