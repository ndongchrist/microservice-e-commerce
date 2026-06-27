"""
Base settings shared by all environments for a stateful service.

Why: we split settings into base / dev / prod (12-factor). Anything that varies
between environments or carries a secret is read from the environment — never
hard-coded. Each service is an independent Django project that owns exactly one
database; no service imports another service's settings or models.
"""
import os
from pathlib import Path

# Three levels up: config/settings/base.py -> service root.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Identifies this service in logs and health output. Set per-container via env.
SERVICE_NAME = os.environ.get("SERVICE_NAME", "service")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")

DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"

# Comma-separated list, e.g. "localhost,auth". "*" is only safe behind the
# Docker network / gateway; prod compose sets an explicit allowlist.
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular_sidecar",  # self-hosted Swagger UI assets (no CDN)
    "drf_spectacular",
    # Local
    "users",
    "health",
]

# Custom user model — email is the username. Must be set before the first
# migration (which is why auth defines it from day one).
AUTH_USER_MODEL = "users.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves static (DRF browsable API + Swagger UI) under gunicorn.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

WSGI_APPLICATION = "config.wsgi.application"

# Database — one per service. Connection details come entirely from env so the
# same image can point at any Postgres instance. CONN_MAX_AGE reuses connections
# across requests instead of reconnecting every time (cheap performance win).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "service"),
        "USER": os.environ.get("POSTGRES_USER", "service"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "service"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
    }
}

# Redis cache. Each service uses a distinct Redis logical DB (set in its .env)
# so cache keys never collide across services.
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# Message broker URL (Celery / event bus). Wired up in a later phase; defined
# here so health checks and config are consistent across services.
RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672//")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Serve static assets straight from app/package dirs so the browsable API
# and Swagger UI render fully styled under gunicorn without a collectstatic
# step. (In production you'd run collectstatic and set this False.)
WHITENOISE_USE_FINDERS = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # The auth-service authenticates callers with the JWTs it issues. Default to
    # requiring authentication; public endpoints (register, login) opt out with
    # AllowAny.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # One predictable error shape for every failure (see core/exceptions.py).
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
}

from datetime import timedelta  # noqa: E402  (kept next to the setting it configures)

SIMPLE_JWT = {
    # Short-lived access tokens limit the blast radius of a leaked token;
    # refresh tokens are longer-lived and rotated on every use.
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.environ.get("ACCESS_TOKEN_MINUTES", "15"))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.environ.get("REFRESH_TOKEN_DAYS", "1"))
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    # Shared with the gateway so it can verify the tokens we sign (HS256 is
    # symmetric). Falls back to SECRET_KEY if no dedicated key is configured.
    "SIGNING_KEY": os.environ.get("JWT_SIGNING_KEY", SECRET_KEY),
    "ALGORITHM": "HS256",
    # Stamp an issuer claim. The Django gateway ignores it; the Kong variant's
    # jwt plugin uses `iss` to look up which credential/secret to verify with.
    "ISSUER": os.environ.get("JWT_ISSUER", "ecommerce-auth"),
}

SPECTACULAR_SETTINGS = {
    "TITLE": f"{SERVICE_NAME} API",
    "DESCRIPTION": f"OpenAPI schema for the {SERVICE_NAME}.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Self-host the Swagger UI bundle (styling works offline / on camera).
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
}
