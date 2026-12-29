"""Webhook signature verification and Gmail bounce/list suppression helpers."""
import hashlib
import hmac


def verify_whatsapp_signature(raw_body: bytes, signature_header: str, app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 header using HMAC-SHA256."""
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def verify_gmail_webhook_secret(header_secret: str, configured_secret: str) -> bool:
    """Verify shared webhook secret for Gmail Pub/Sub push notifications."""
    if not configured_secret:
        return True
    if not header_secret:
        return False
    return hmac.compare_digest(header_secret, configured_secret)


def detect_gmail_suppression(sender: str, headers: dict | None = None) -> str | None:
    """Return a suppression reason if the email is a bounce or mailing list, else None."""
    normalized_sender = (sender or "").strip().lower()
    if any(
        prefix in normalized_sender
        for prefix in ("mailer-daemon@", "postmaster@", "bounce@", "no-reply@", "noreply@")
    ):
        return "automated_sender_or_bounce"

    if not headers:
        return None

    lowered = {str(k).lower(): str(v).lower() for k, v in headers.items()}
    if "list-unsubscribe" in lowered or "list-id" in lowered:
        return "mailing_list_header"
    if lowered.get("precedence") in ("bulk", "list", "junk"):
        return "bulk_precedence"
    auto_submitted = lowered.get("auto-submitted", "")
    if auto_submitted and auto_submitted != "no":
        return "auto_submitted"
    return None
