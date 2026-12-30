"""Base settings shared by every environment.

Everything that changes between machines comes from environment variables, so
the same code runs locally, in tests and on Vercel. See README.md for the list.
"""

import os
from pathlib import Path

from config.database import database_settings

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def load_local_env_file(path):
    """Read KEY=VALUE lines from a local .env file into os.environ.

    Variables already set in the shell win over the file. The file is git-ignored
    and does not exist on Vercel, where the variables come from the project settings.
    """
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_local_env_file(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Core security ---------------------------------------------------------

# No default on purpose: if the variable is missing, Django refuses to start
# instead of running with a known key.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
# Fernet key that encrypts the MFA secrets in the database (TD-S11). Required outside DEBUG.
# Keep it apart from the database and the code; losing it locks MFA users out.
MFA_ENCRYPTION_KEY = os.environ.get("MFA_ENCRYPTION_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", default=False)
# Vercel sets these for each deployment (VERCEL_URL: this deployment; VERCEL_BRANCH_URL and
# VERCEL_PROJECT_PRODUCTION_URL: the stable domains). They are added automatically, so every
# deployment's own address is accepted. Requires "Expose system environment variables" in Vercel.
VERCEL_HOSTS = [
    host for host in (
        os.environ.get("VERCEL_URL", ""),
        os.environ.get("VERCEL_BRANCH_URL", ""),
        os.environ.get("VERCEL_PROJECT_PRODUCTION_URL", ""),
    ) if host
]
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1") + VERCEL_HOSTS
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS") + [f"https://{host}" for host in VERCEL_HOSTS]

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Vercel terminates TLS
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 3600
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# --- Applications ----------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.clients",
    "apps.production",
    "apps.portal",
    "apps.notifications",
    "apps.crm",
    "apps.onboarding",
    "apps.strategy",
    "apps.ai",
    "apps.emails",
    "apps.finance",
    "apps.holidays",
    "apps.boosts",
    "apps.reports",
    "apps.tasks",
    "apps.core",
    "apps.transfer",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # picks the language per request
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.PersonLanguageMiddleware",  # the signed-in person's own language (NFR-005)
    "apps.core.middleware.StaffOnlyAdminMiddleware",  # D-127: /admin/ is a 404 for non-staff
    "apps.accounts.middleware.ActiveMembershipMiddleware",
    "apps.accounts.middleware.OrganizationTimezoneMiddleware",
    "apps.accounts.middleware.MFAEnforcementMiddleware",
    "apps.accounts.middleware.IdleTimeoutMiddleware",
    "apps.clients.focus.FocusMiddleware",  # focus mode: the whole platform on one client (NAV-026)
    "apps.core.middleware.DailyJobsMiddleware",
    "apps.core.db_routing.PrimaryAfterWriteMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Form field errors are rendered from web/templates, so they can carry role="alert" (a11y, DLV-082).
FORM_RENDERER = "apps.core.forms_renderer.ProjectFormRenderer"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "web" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.notifications.context_processors.unread_notifications",
                "apps.accounts.context_processors.organization_switcher",
                "apps.accounts.context_processors.birthday_celebration",
                "apps.accounts.context_processors.viewer_time_zone",
                "apps.accounts.context_processors.support_whatsapp",
                "apps.accounts.context_processors.realtime_polling",
                "apps.core.seo.site_meta",
                "apps.core.navigation.navigation",
            ],
        },
    },
]

# --- Database ----------------------------------------------------------------
# Production: PostgreSQL, from two connection strings (see .env.example):
#   DATABASE_URL_READWRITE  the primary; every write goes here, and reads that must be current
#   DATABASE_URL_READONLY   optional; reads of lists, counts and reports go here (alias "replica")
# Without DATABASE_URL_READWRITE the local Docker PostgreSQL is used (docker-compose.yml).
# The database engine is PostgreSQL only (decision D-04, changed 2026-11-16).

DATABASES = database_settings(os.environ)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# No cache is configured: sign-in attempt counts live in the database (LoginFailure),
# so every instance shares them and no cache table is needed.

# --- Auth ------------------------------------------------------------------

AUTH_USER_MODEL = "accounts.User"
# Read replica routing (apps/core/db_routing.py). Seconds after a change during which the same
# person reads from the primary. PROPOSAL: 5; confirm with the replica lag measured in production.
DB_PRIMARY_STICKY_SECONDS = int(os.environ.get("DB_PRIMARY_STICKY_SECONDS", "5"))
DATABASE_ROUTERS = ["apps.core.db_routing.ReplicaRouter"]

# Idle sign-out (TD-S8, answer 6A). 8 hours is a PROPOSAL, not yet confirmed by the product owner.
SESSION_IDLE_TIMEOUT_SECONDS = int(os.environ.get("SESSION_IDLE_TIMEOUT_SECONDS", str(8 * 3600)))

# Email is the only way to sign in (TD-S5). EmailBackend extends ModelBackend, so permissions still work.
AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.EmailBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

# --- Internationalization --------------------------------------------------
# Product UI is Brazilian Portuguese. Stored times are UTC; the UI converts
# them to the organization's timezone.

LANGUAGE_CODE = "en"
LANGUAGES = [
    ("en", "English"),
    ("pt-br", "Português (Brasil)"),
    ("pt-pt", "Português (Portugal)"),
    ("es", "Español"),
    ("fr", "Français"),
    ("it", "Italiano"),
    ("de", "Deutsch"),
]
LOCALE_PATHS = [BASE_DIR / "web" / "locale"]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- Static files ----------------------------------------------------------
# WhiteNoise serves static files straight from the app folders, so the site
# works on Vercel without a separate collectstatic step.

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "web" / "static"]
WHITENOISE_USE_FINDERS = True
# STATIC_ROOT is intentionally not set: nothing runs collectstatic (see docs/deployment.md).

# Uploaded files are not stored here yet: Vercel's filesystem is read-only
# and temporary. Media is a URL field until a storage decision is made.

# --- Email (SMTP) -----------------------------------------------------------
# Locally the defaults point to the Mailpit container (see docker-compose.yml).
# In production set these to the real SMTP provider (see docs/deployment.md).
# Tests never send real mail: Django's test runner uses an in-memory outbox.

EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "127.0.0.1")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "1025"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=False)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", default=False)
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "MídiaOS <no-reply@conceito.com.br>")

# Public address of the site, used to build links inside emails.
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8080").rstrip("/")
# Search engines may index the public pages only when this is "1" (off until the site opens).
SITE_INDEXABLE = os.environ.get("SITE_INDEXABLE", "0").strip() == "1"

# WhatsApp support button for team users (D-66, AUTH-042). Digits with country code; empty hides the button.
SUPPORT_WHATSAPP_NUMBER = os.environ.get("SUPPORT_WHATSAPP_NUMBER", "")

# The AI provider of the drafts (ARC-007, D-214). Empty turns every AI feature off. "simulated" writes fixed text on
# this machine, to try the flow: it calls nobody and costs nothing. A real provider is not chosen yet.
AI_PROVIDER = os.environ.get("AI_PROVIDER", "").strip()
# How many texts one company can ask for in a month. PROPOSAL.
AI_MONTHLY_CALLS = int(os.environ.get("AI_MONTHLY_CALLS", "100"))

# Chats refresh by polling every N seconds (D-64, G-12). 0 turns polling off. A bad value falls back to 5.
try:
    REALTIME_POLL_SECONDS = max(0, int(os.environ.get("REALTIME_POLL_SECONDS", "5")))
except ValueError:
    REALTIME_POLL_SECONDS = 5

# Copying clients to another instance (specs/modules/data-transfer.md). Off by default; turn it on only for the copy.
# The token gives access to all the clients of the one organization named here.
DATA_TRANSFER_ENABLED = env_bool("DATA_TRANSFER_ENABLED", default=False)
DATA_TRANSFER_TOKEN = os.environ.get("DATA_TRANSFER_TOKEN", "")
DATA_TRANSFER_ORGANIZATION = os.environ.get("DATA_TRANSFER_ORGANIZATION", "")

# How long a password reset link stays valid, in seconds (one day).
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

# Shown in the client portal's contact page.
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "contato@conceito.com.br")

# --- Logging ------------------------------------------------------------------
# Everything goes to standard output: Vercel and Docker both collect it.
# Failed emails, failed notifications and server errors are logged here (TD-14).

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "apps.accounts": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "apps.notifications": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}
