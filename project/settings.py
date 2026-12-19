"""Django settings for alexa-tarot.

Template: docs/django-project-setup.md (Spanish admin variant).
"""

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# .env is a pure selector: only ENV lives there.
load_dotenv(BASE_DIR / ".env")
ENV = os.getenv("ENV", "dev")

# override=True so project config wins over shell-injected variables.
load_dotenv(BASE_DIR / f".env.{ENV}", override=True)

# The test runner needs a key even on a fresh checkout (the real .env files are
# gitignored). This value is never used outside `manage.py test`.
IS_TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
SECRET_KEY = os.getenv("SECRET_KEY") or ("test-only-secret-" + "0" * 40 if IS_TESTING else None)

# Compare case-insensitively: `DEBUG=true` under `== "True"` silently means False.
DEBUG = os.getenv("DEBUG", "False").strip().lower() == "true"

# Strip and drop empties: a stray space raises DisallowedHost, an empty entry is a wildcard.
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "").split(",") if h.strip()]

# portless injects PORTLESS_URL per checkout, so a copied .env.dev resolves each sibling.
HOST = (os.getenv("PORTLESS_URL", "") or os.getenv("HOST", "")).rstrip("/")

# portless (and Cloudflare Tunnel) rewrite Host and send the real domain in
# X-Forwarded-Host. Without this, CSRF compares the Origin against 127.0.0.1:PORT
# and every POST on the portless domain is rejected with 403.
USE_X_FORWARDED_HOST = os.getenv("USE_X_FORWARDED_HOST", "False").strip().lower() == "true"

# --- Security hardening ---------------------------------------------------
# Values live in env vars; defaults are prod-safe because DEBUG=False flips them on.
# SECURE_PROXY_SSL_HEADER is mandatory behind Traefik/Coolify: without it
# request.is_secure() is False and SECURE_SSL_REDIRECT becomes a redirect loop.
# HSTS is NOT set here: the proxy already sends it (two sources, two policies).
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", str(not DEBUG)).strip().lower() == "true"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", str(not DEBUG)).strip().lower() == "true"
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", str(not DEBUG)).strip().lower() == "true"

csrf_trusted = os.getenv("CSRF_TRUSTED_ORIGINS")
if csrf_trusted and csrf_trusted != "None":
    CSRF_TRUSTED_ORIGINS = [
        origin.strip().rstrip("/") for origin in csrf_trusted.split(",") if origin.strip()
    ]

# Dev: a copied .env.dev must work in any sibling checkout, so accept this
# checkout's own portless domain (already resolved into HOST).
if DEBUG and HOST:
    _dev_host = urlparse(HOST).hostname or ""
    if _dev_host and _dev_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_dev_host)
    if _dev_host.endswith(".localhost") and ".localhost" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(".localhost")
    if "CSRF_TRUSTED_ORIGINS" in globals() and HOST not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(HOST)

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "unfold.contrib.inlines",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "project" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "project.wsgi.application"

# --- Database -------------------------------------------------------------
if IS_TESTING:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.path.join(BASE_DIR, "testing.sqlite3"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": os.environ.get("DB_ENGINE", "django.db.backends.sqlite3"),
            "NAME": os.environ.get("DB_NAME", os.path.join(BASE_DIR, "db.sqlite3")),
            "USER": os.environ.get("DB_USER", ""),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", ""),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- i18n -----------------------------------------------------------------
LANGUAGE_CODE = "es"
TIME_ZONE = "America/Mexico_City"
USE_I18N = True
USE_TZ = True

# Only for Unfold-only strings (it ships no Spanish catalog); Django's own
# catalogs merge with this one, they are not replaced.
LOCALE_PATHS = [BASE_DIR / "locale"]

DATE_FORMAT = "d/m/Y"
TIME_FORMAT = "H:i"
DATETIME_FORMAT = f"{DATE_FORMAT} {TIME_FORMAT}"

# --- Static ---------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")

staticfiles_backend = (
    "django.contrib.staticfiles.storage.StaticFilesStorage"
    if IS_TESTING
    else "whitenoise.storage.CompressedManifestStaticFilesStorage"
)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": staticfiles_backend},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Redirects ------------------------------------------------------------
LOGIN_REDIRECT_URL = "/admin/"
LOGOUT_REDIRECT_URL = "/admin/"

# --- GoWA (WhatsApp channel) ---------------------------------------------
GOWA_BASE_URL = os.getenv("GOWA_BASE_URL", "").rstrip("/")
GOWA_USER = os.getenv("GOWA_USER", "")
GOWA_PASSWORD = os.getenv("GOWA_PASSWORD", "")
GOWA_WEBHOOK_SECRET = os.getenv("GOWA_WEBHOOK_SECRET", "")

# --- LLM (OpenRouter) -----------------------------------------------------
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "anthropic/claude-haiku-5.5")

# --- Admin (Unfold) -------------------------------------------------------
# Explicit navigation: the dashboard is six models and one operator. Add a link
# when a model is added; no template override to keep in sync with Unfold.
UNFOLD = {
    "SITE_TITLE": "Alexa Tarot — Dashboard",
    "SITE_HEADER": "Alexa Tarot",
    "SITE_SUBHEADER": "Dashboard de operación",
    "SITE_URL": "/",
    "SITE_SYMBOL": "auto_awesome",
    # Favicon only: header/subheader stay visible (SITE_LOGO would replace them).
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "sizes": "32x32",
            "type": "image/png",
            "href": lambda request: static("favicon.png"),
        },
    ],
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": False,
    "ENVIRONMENT": "utils.callbacks.environment_callback",
    "THEME": "light",
    # Admin assets on every page (Unfold's index bypasses admin/base_site.html).
    "STYLES": [lambda request: static("css/style.css")],
    "SCRIPTS": [lambda request: static("js/translate_simplebar.js")],
    # Brand blue (~#0066FF), same scale as the services dashboard.
    "COLORS": {
        "primary": {
            "50": "oklch(0.97 0.03 261)",
            "100": "oklch(0.92 0.05 261)",
            "200": "oklch(0.85 0.09 261)",
            "300": "oklch(0.75 0.14 261)",
            "400": "oklch(0.66 0.19 261)",
            "500": "oklch(0.56 0.24 261)",  # ~#0066FF
            "600": "oklch(0.50 0.21 261)",
            "700": "oklch(0.44 0.18 261)",
            "800": "oklch(0.36 0.14 261)",
            "900": "oklch(0.29 0.10 261)",
            "950": "oklch(0.22 0.07 261)",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": _("Operación"),
                "separator": True,
                "items": [
                    {
                        "title": _("Conversaciones"),
                        "icon": "forum",
                        "link": reverse_lazy("admin:core_conversation_changelist"),
                    },
                    {
                        "title": _("Mensajes"),
                        "icon": "chat",
                        "link": reverse_lazy("admin:core_message_changelist"),
                    },
                    {
                        "title": _("Lecturas"),
                        "icon": "auto_awesome",
                        "link": reverse_lazy("admin:core_reading_changelist"),
                    },
                ],
            },
            {
                "title": _("Mazo"),
                "separator": True,
                "items": [
                    {
                        "title": _("Barajas"),
                        "icon": "filter_vintage",
                        "link": reverse_lazy("admin:core_deck_changelist"),
                    },
                    {
                        "title": _("Cartas"),
                        "icon": "style",
                        "link": reverse_lazy("admin:core_deckcard_changelist"),
                    },
                    {
                        "title": _("Tiradas"),
                        "icon": "view_quilt",
                        "link": reverse_lazy("admin:core_spread_changelist"),
                    },
                    {
                        "title": _("Posiciones"),
                        "icon": "table_rows",
                        "link": reverse_lazy("admin:core_spreadposition_changelist"),
                    },
                    {
                        "title": _("Laboratorio"),
                        "icon": "science",
                        "link": reverse_lazy("admin:core_lab"),
                    },
                ],
            },
            {
                "title": _("Cola"),
                "separator": True,
                "items": [
                    {
                        "title": _("Trabajos"),
                        "icon": "pending_actions",
                        "link": reverse_lazy("admin:core_job_changelist"),
                    },
                ],
            },
            {
                "title": _("Configuración"),
                "separator": True,
                "items": [
                    {
                        "title": _("Agentes"),
                        "icon": "psychology",
                        "link": reverse_lazy("admin:core_agent_changelist"),
                    },
                    {
                        "title": _("Prompts"),
                        "icon": "edit_note",
                        "link": reverse_lazy("admin:core_prompt_changelist"),
                    },
                    {
                        "title": _("Productos"),
                        "icon": "sell",
                        "link": reverse_lazy("admin:core_product_changelist"),
                    },
                ],
            },
            {
                "title": _("Acceso"),
                "separator": True,
                "items": [
                    {
                        "title": _("Usuarios"),
                        "icon": "person",
                        "link": reverse_lazy("admin:auth_user_changelist"),
                    },
                    {
                        "title": _("Grupos"),
                        "icon": "group",
                        "link": reverse_lazy("admin:auth_group_changelist"),
                    },
                ],
            },
        ],
    },
}

# --- Test overrides (MUST stay last) -------------------------------------
# The test client speaks plain HTTP; the prod HTTPS redirect would turn every
# request into a 301 and Secure cookies cannot be set. Assigned earlier in this
# file, so this block only works at the end.
if IS_TESTING:
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    for _test_host in ("localhost", "127.0.0.1", "testserver"):
        if _test_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_test_host)
