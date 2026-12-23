"""Fernet symmetric encryption helpers for storing channel credentials securely."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _get_fernet() -> Fernet:
    raw_key = getattr(settings, "CREDENTIAL_ENCRYPTION_KEY", "") or ""
    if raw_key:
        key_bytes = raw_key.encode("utf-8")
        return Fernet(key_bytes)

    # Local dev/test fallback derived deterministically from SECRET_KEY
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    derived_key = base64.urlsafe_b64encode(digest)
    return Fernet(derived_key)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a plaintext secret string into a Fernet token string."""
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a Fernet token string back to plaintext."""
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt credential with configured key.") from exc
