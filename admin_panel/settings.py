"""Django settings for the admin panel.

Django is used only for its admin site. It reads the same database as the
FastAPI app (DATABASE_URL), so both always see the same data.
"""
import os
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() == "true"
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")


def _database_from_url(url: str) -> dict:
    """Turn the same DATABASE_URL that SQLAlchemy uses into Django's format."""
    if url.startswith("sqlite"):
        path = url.split("sqlite:///", 1)[1]
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": str((BASE_DIR / path) if not path.startswith("/") else path)}
    parsed = urlparse(url)
    engines = {"postgresql": "django.db.backends.postgresql", "mysql": "django.db.backends.mysql"}
    scheme = parsed.scheme.split("+")[0]  # postgresql+psycopg2 -> postgresql
    return {
        "ENGINE": engines[scheme],
        "NAME": parsed.path.lstrip("/"),
        "USER": parsed.username or "",
        "PASSWORD": parsed.password or "",
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
    }


DATABASES = {"default": _database_from_url(os.getenv("DATABASE_URL", "sqlite:///./job_tracker.db"))}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "admin_panel.tracker",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "admin_panel.urls"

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
            ],
        },
    },
]

# The FastAPI app stores naive UTC datetimes, so Django must not convert time zones.
USE_TZ = False
TIME_ZONE = "UTC"
LANGUAGE_CODE = "en-us"

# The admin's CSS/JS files are served by FastAPI (see app/main.py) at this URL.
STATIC_URL = "/admin-static/"
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
