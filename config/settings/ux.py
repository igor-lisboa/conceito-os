"""Settings for the UX audit server (scripts/audit/ux_audit.py only).

A throwaway SQLite file holds demo data only (seed_demo_accounts). HTTPS redirects are off because the audit
runs on http://127.0.0.1. Never point this at a real database or deploy it: the keys below are for the audit.
"""

import os

from .base import *  # noqa: F401,F403

SECRET_KEY = "ux-audit-only-secret-key"
MFA_ENCRYPTION_KEY = "1OdtVyP4W-5XAoFCefzo8FN2CMQoYg6Bos_BB8uqT_E="  # audit only
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ["UX_DB_PATH"],
    }
}
DATABASE_ROUTERS = []

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ux"}}
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
# Demo people only: no email ever leaves this server, whatever the .env file says.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
