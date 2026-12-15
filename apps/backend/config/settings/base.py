"""Settings shared by every environment. Configuration comes from env vars."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_ROOT = Path(os.environ.get("STORAGE_ROOT", BASE_DIR.parents[1] / "storage"))


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


# Values that only exist so a fresh checkout runs locally; production refuses them.
PLACEHOLDER_SECRETS = {"", "change-me", "dev-only-change-me", "dev-internal-token"}


def require_secret(name: str, value: str, min_length: int = 24) -> None:
    """Fail fast (production) when a secret is missing, a placeholder or too short."""
    if value.strip() in PLACEHOLDER_SECRETS or len(value.strip()) < min_length:
        raise ImproperlyConfigured(
            f"{name} chưa được đặt hoặc còn giá trị mẫu (cần >= {min_length} ký tự). "
            "Chạy scripts/gen-secrets.sh rồi dán vào .env."
        )


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = [
    h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",") if h
]
# The browser talks to Next.js (:3000), which proxies /api/* to Django with Host=backend:8000,
# so Django's same-origin check can never match: list the web origins explicitly.
CSRF_TRUSTED_ORIGINS = [
    o
    for o in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if o
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "org",
    "media",
    "workflows",
    "departments.marketing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "stensor"),
        "USER": os.environ.get("POSTGRES_USER", "stensor"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "stensor"),
        "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# --- service identity ------------------------------------------------------------------------
# Every service has its own bearer token (never one shared secret): the backend uses an agent's
# token to call it, and accepts an agent's callbacks only for tasks of that agent's capabilities.
DEV_SERVICE_TOKEN = "dev-internal-token"  # local runs only; production refuses it


def agent_service(department: str, url_env: str, default_url: str, token_env: str) -> dict:
    return {
        "department": department,
        "url": os.environ.get(url_env, default_url),
        "token": os.environ.get(token_env, DEV_SERVICE_TOKEN),
        "token_env": token_env,  # named in configuration errors
    }


# --- agents / orchestrator -------------------------------------------------------------------
# slug -> department, base URL and token. Add an entry per agent service (department rows and
# capabilities are created from it by `sync_agents`).
AGENT_SERVICES = {
    "marketing-planner": agent_service(
        "marketing", "PLANNER_URL", "http://planner:8000", "PLANNER_TOKEN"
    ),
    "marketing-producer": agent_service(
        "marketing", "PRODUCER_URL", "http://producer:8000", "PRODUCER_TOKEN"
    ),
}
# Tools the backend queries directly (catalog/preview only; heavy work goes through agents).
TTS_URL = os.environ.get("TTS_URL", "http://tts:8000")
TTS_TOKEN = os.environ.get("TTS_TOKEN", DEV_SERVICE_TOKEN)
# Where agents POST task events (must be reachable from the agent containers).
BACKEND_INTERNAL_URL = os.environ.get("BACKEND_INTERNAL_URL", "http://backend:8000")
TASK_STALE_SECONDS = int(os.environ.get("TASK_STALE_SECONDS", "90"))
TASK_MAX_ATTEMPTS = int(os.environ.get("TASK_MAX_ATTEMPTS", "3"))
ORCHESTRATOR_TICK_SECONDS = float(os.environ.get("ORCHESTRATOR_TICK_SECONDS", "1"))
SAMPLE_MAX_MB = int(os.environ.get("SAMPLE_MAX_MB", "300"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

REST_FRAMEWORK["EXCEPTION_HANDLER"] = "core.errors.api_exception_handler"  # noqa: F821
