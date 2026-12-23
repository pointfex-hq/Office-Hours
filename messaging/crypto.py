"""Encryption for provider secrets at rest (Fernet, never logged)."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


class CryptoError(Exception):
    pass


def _key():
    raw = getattr(settings, "CREDENTIALS_ENCRYPTION_KEY", "") or ""
    if raw:
        return raw.encode("utf-8")
    # Deterministic local-only key derivation; production sets the env var.
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_text(plain):
    if plain in (None, ""):
        return ""
    return Fernet(_key()).encrypt(str(plain).encode("utf-8")).decode("ascii")


def decrypt_text(cipher):
    if cipher in (None, ""):
        return ""
    try:
        return Fernet(_key()).decrypt(str(cipher).encode("ascii")).decode("utf-8")
    except InvalidToken as error:
        raise CryptoError("Stored credential cannot be decrypted with this key") from error
