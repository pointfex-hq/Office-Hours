"""Startup environment variable validation for fail-fast configuration."""
import logging
import os

logger = logging.getLogger(__name__)

REQUIRED_PROD_ENV_VARS = [
    "DJANGO_SECRET_KEY",
    "DATABASE_URL",
    "JWT_SECRET_KEY",
    "CREDENTIAL_ENCRYPTION_KEY",
]


def validate_required_env_vars(strict: bool = False) -> list[str]:
    """Check required environment variables and log missing names only (never values).

    When strict=True (non-debug mode), raises RuntimeError if any required variable is missing.
    """
    missing = [var for var in REQUIRED_PROD_ENV_VARS if not os.environ.get(var)]
    if missing:
        msg = f"Missing env vars: {', '.join(missing)}"
        logger.warning(msg)
        if strict:
            raise RuntimeError(msg)
    return missing
