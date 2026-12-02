"""Django settings for SIGA (armory-inventory).

Values that change per environment come from environment variables (see
.env.example). Local development falls back to SQLite so the project runs
without a Postgres server; production/Docker uses Postgres via DATABASE_URL.
"""
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = [h for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [
    o for o in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if o
]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.inventory",
    "apps.inteligencia",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.ModuloMiddleware",
    "apps.inventory.middleware.CompaniaContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.inventory.context_processors.compania_actual",
                "apps.accounts.context_processors.modulo_activo",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.parse(
        os.getenv("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.AllowlistModelBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "media/"  # never served directly: photos go through an authenticated view

# Uploaded files (issue #38 photos, ADR-0009). In Railway they go to a private
# Storage Bucket (S3-compatible) whenever its variables are present; without
# them (local dev) they fall back to MEDIA_ROOT on disk.
AWS_S3_BUCKET_NAME = os.getenv("AWS_S3_BUCKET_NAME", "")
if AWS_S3_BUCKET_NAME:
    _default_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": AWS_S3_BUCKET_NAME,
            "endpoint_url": os.getenv("AWS_ENDPOINT_URL") or None,
            "region_name": os.getenv("AWS_DEFAULT_REGION") or None,
            "access_key": os.getenv("AWS_ACCESS_KEY_ID", ""),
            "secret_key": os.getenv("AWS_SECRET_ACCESS_KEY", ""),
            "addressing_style": os.getenv("AWS_S3_ADDRESSING_STYLE", "virtual"),
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": True,
            "file_overwrite": False,
        },
    }
else:
    _default_storage = {"BACKEND": "django.core.files.storage.FileSystemStorage"}

STORAGES = {
    "default": _default_storage,
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "accounts:login"
# Users with a single module; with both they land on /modulo/ (issue #38,
# see apps.accounts.views.LoginView.get_default_redirect_url).
LOGIN_REDIRECT_URL = "inventory:armamento_list"

# --- SIGA domain config -------------------------------------------------
# Allowlist of emails permitted to access the system (RF-01). Comma-separated.
AUTHORIZED_EMAILS = [
    e.strip().lower()
    for e in os.getenv(
        "AUTHORIZED_EMAILS",
        "davidbg91@gmail.com,jhon1991losada@gmail.com,pololuis500@gmail.com",
    ).split(",")
    if e.strip()
]

# Seed name for the single unit (RF-03 / NO-1).
DEFAULT_UNIDAD = os.getenv("DEFAULT_UNIDAD", "Batallón de Selva No. 52")
