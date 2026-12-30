"""Redaction utilities for logs and n8n workflow execution exports (E13, NFR-01).

Strips message bodies, OAuth/API tokens, secrets and phone numbers before
execution data or diagnostics are persisted or shared.
"""
import copy
import re

REDACTED = "[REDACTED]"

_BODY_KEYS = {
    "text",
    "body",
    "draft",
    "message",
    "snippet",
    "caption",
    "raw_body",
}
_SECRET_KEYS = {
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "app_secret",
    "secret",
    "password",
    "authorization",
    "verify_token",
    "client_secret",
}
_PHONE_KEYS = {
    "phone",
    "phone_number",
    "wa_id",
    "from",
    "to",
    "recipient",
    "recipient_id",
    "sender_id",
    "display_phone_number",
}

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-+/=]+", re.IGNORECASE)
_PHONE_RE = re.compile(r"\+?\d[\d\-\s]{7,15}\d")


def redact_text(value):
    """Redact bearer tokens and phone-like numbers from a string."""
    if not isinstance(value, str):
        return value
    cleaned = _BEARER_RE.sub(rf"\1{REDACTED}", value)
    cleaned = _PHONE_RE.sub(REDACTED, cleaned)
    return cleaned


def redact_payload(data):
    """Deep-copy and redact sensitive fields from dicts/lists (E13)."""
    if isinstance(data, list):
        return [redact_payload(item) for item in data]
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            lowered = str(key).lower()
            if lowered in _BODY_KEYS or lowered in _SECRET_KEYS or lowered in _PHONE_KEYS:
                result[key] = REDACTED
            else:
                result[key] = redact_payload(value)
        return result
    if isinstance(data, str):
        return redact_text(data)
    return copy.deepcopy(data)


def sanitize_n8n_workflow(workflow):
    """Remove credentials, webhook secrets and sample payloads from an n8n export."""
    sanitized = copy.deepcopy(workflow)
    for node in sanitized.get("nodes", []) or []:
        if not isinstance(node, dict):
            continue
        if "credentials" in node:
            node["credentials"] = {
                cred_type: {"id": "REPLACE_WITH_CREDENTIAL_ID", "name": cred_type}
                for cred_type in node["credentials"]
            }
        params = node.get("parameters")
        if isinstance(params, dict):
            for key in ("headerParameters", "bodyParameters", "jsonBody"):
                if key in params and isinstance(params[key], (dict, list)):
                    params[key] = redact_payload(params[key])
    sanitized.pop("pinData", None)
    return sanitized
