"""Settings for the ISP CRM example project demonstrating djslots."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

SECRET_KEY = "example-isp-crm-secret-key"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Third-party integrations:
    "django_htmx",
    "waffle",
    "flags",
    "constance",
    "guardian",
    "rules",
    # Slot framework & host:
    "djslots",
    "crm_core",
    # Independent plugins (add/remove here without editing host templates):
    "billing",
    "tickets",
    "monitoring",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "waffle.middleware.WaffleMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "crm_core.middleware.DemoPersonaMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "rules.permissions.ObjectPermissionBackend",
    "guardian.backends.ObjectPermissionBackend",
]

ROOT_URLCONF = "isp_crm.urls"
STATIC_URL = "/static/"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "crm_core.context_processors.slot_integrations",
            ],
        },
    }
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# django-constance
CONSTANCE_BACKEND = "constance.backends.database.DatabaseBackend"
CONSTANCE_CONFIG = {
    "SHOW_PROMO_BANNER": (True, "Show global promo/announcement banner slot", bool),
    "DISABLE_MONITORING_UI": (False, "Operational kill switch for monitoring UI", bool),
}

# django-flags (CFPB)
FLAGS = {
    "MAINTENANCE_BANNER": [
        {"condition": "parameter", "value": "maint_banner=1"},
    ],
}

# django-waffle
WAFFLE_OVERRIDE = True

# django-guardian
ANONYMOUS_USER_NAME = None

DJSLOTS = {
    "STRICT": False,  # Demonstrate failure isolation with monitoring's broken widget
    "DEBUG_OVERLAY": True,
    "FEATURE_CHECKER": "crm_core.integrations.is_feature_enabled",
    "PERMISSION_CHECKER": "crm_core.integrations.has_permission",
}

# Toggle to demonstrate failure isolation in the monitoring plugin
MONITORING_BROKEN_WIDGET = True
