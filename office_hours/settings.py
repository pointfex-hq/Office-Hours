"""Django configuration for the single-service instructor portal."""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def csv_setting(name):
    return [s.strip() for s in os.getenv(name, "").split(",") if s.strip()]


def validate_environment():
    names = ["ALLOWED_HOSTS", "DATABASE_URL", "DJANGO_SECRET_KEY"]
    missing = [name for name in names if not os.getenv(name, "").strip()]
    if missing:
        raise ImproperlyConfigured("Missing env vars: " + ", ".join(missing))
    for name in names:
        if "replace_with_local_" in os.environ[name]:
            raise ImproperlyConfigured("Replace placeholder in " + name)


validate_environment()
ALLOWED_HOSTS = csv_setting("ALLOWED_HOSTS")
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("Specify individual ALLOWED_HOSTS")
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DEBUG", "").lower() == "true"
CSRF_TRUSTED_ORIGINS = csv_setting("CSRF_TRUSTED_ORIGINS")

try:
    db = dj_database_url.config(conn_health_checks=True)
except (ValueError, TypeError, KeyError):
    raise ImproperlyConfigured("Invalid DATABASE_URL") from None
if db.get("ENGINE") != "django.db.backends.postgresql" or not db.get("NAME"):
    raise ImproperlyConfigured("A PostgreSQL DATABASE_URL is required")
db.setdefault("OPTIONS", {}).setdefault("connect_timeout", 5)
DATABASES = {"default": db}

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "office_hours",
    "messaging",
    "accounts",
    "packages",
    "ai",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.JWTAuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "office_hours.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ],
        },
    }
]
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_URL = "/static/"
TIME_ZONE = "Asia/Dhaka"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# n8n dispatch endpoint for channel replies (WBS 1.5.2). Optional at startup;
# dispatch fails closed with an unknown outcome when it is not configured.
N8N_DISPATCH_URL = os.getenv("N8N_DISPATCH_URL", "")
N8N_DISPATCH_TOKEN = os.getenv("N8N_DISPATCH_TOKEN", "")

# Authentication: bcrypt password hashing and JWT sessions (access + refresh).
PASSWORD_HASHERS = ["django.contrib.auth.hashers.BCryptSHA256PasswordHasher"]
JWT_SECRET = os.getenv("JWT_SECRET", "")

# Provider secrets at rest (Fernet). Falls back to a SECRET_KEY-derived key
# for local development only; production must set the explicit key.
CREDENTIALS_ENCRYPTION_KEY = os.getenv("CREDENTIALS_ENCRYPTION_KEY", "")

# Outbound provider calls are simulated while DRY_RUN is true (the default).
DRY_RUN = os.getenv("DRY_RUN", "true").strip().lower() not in ("false", "0", "no")

# Public origin used when compiling webhook callback URLs for onboarding.
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "")

# Browser origins allowed to call the JSON APIs.
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/dashboard/"
LOGOUT_REDIRECT_URL = "/login/"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "inbox"
LOGOUT_REDIRECT_URL = "login"
OFFICE_HOURS_DEMO_DISPATCH_URL = os.getenv("OFFICE_HOURS_DEMO_DISPATCH_URL", "")
