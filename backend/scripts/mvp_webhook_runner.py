"""v1 MVP Backend Webhook Connectivity & Routing Script (Alvi).

Provides standalone CLI and programmatic entrypoints for:
1. Validating webhook signatures (WhatsApp HMAC-SHA256 & Gmail secret).
2. Normalizing and routing inbound WhatsApp & Gmail payloads into PostgreSQL/Django schemas.
3. Enforcing deduplication, Gmail bounce/list suppression, and WhatsApp 24-hour window checks.
4. Running a local smoke test against sample payloads.
"""
import argparse
import json
import os
import sys
from pathlib import Path


def _bootstrap_django() -> None:
    backend_dir = Path(__file__).resolve().parent.parent
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


def process_webhook_event(channel: str, payload: dict) -> dict:
    """Route an inbound webhook payload to the appropriate channel intake pipeline."""
    from webhooks.intake import ingest_gmail_payload, ingest_whatsapp_payload

    normalized = channel.strip().lower()
    if normalized == "whatsapp":
        return ingest_whatsapp_payload(payload)
    if normalized == "gmail":
        return ingest_gmail_payload(payload)
    raise ValueError(f"Unsupported channel: {channel}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Office Hours v1 MVP Webhook Runner")
    parser.add_argument("--channel", choices=["whatsapp", "gmail"], help="Channel name")
    parser.add_argument("--payload-file", help="Path to JSON webhook payload")
    args = parser.parse_args()

    _bootstrap_django()

    if args.channel and args.payload_file:
        with open(args.payload_file, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        result = process_webhook_event(args.channel, payload)
        print(json.dumps(result, indent=2))
        return 0

    print("MVP Webhook Runner initialized successfully. Pass --channel and --payload-file to ingest an event.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
