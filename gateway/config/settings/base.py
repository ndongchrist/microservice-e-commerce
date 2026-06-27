"""
Base settings for the gateway.

Why the gateway is different: it owns no data. Its job is to be the single
public entry point — validate JWTs, forward verified identity to downstream
services, and rate-limit. Django still requires a DATABASES setting, so we point
it at a throwaway SQLite file and skip migrations entirely (SKIP_MIGRATE=true in
its .env). Nothing is persisted here.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SERVICE_NAME = os.environ.get("SERVICE_NAME", "gateway")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")

DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"

ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
    # Local
    "health",
]

MIDDLEWARE = [
    "core.middleware.RequestIDMiddleware",  # mint/propagate correlation id first
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# CORS: explicit allowlist (never "*") since the gateway is the public edge a
# browser frontend would call. Configure real origins via env in each env.
CORS_ALLOWED_ORIGINS = [
    o for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173"
    ).split(",") if o
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Throwaway DB only to satisfy Django; the gateway persists nothing.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "gateway.sqlite3",
    }
}

# Redis backs rate limiting (and request caching if needed).
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/5")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# Downstream service base URLs (used from Phase 4 onward for proxying).
DOWNSTREAM_SERVICES = {
    "auth": os.environ.get("AUTH_SERVICE_URL", "http://auth:8000"),
    "catalog": os.environ.get("CATALOG_SERVICE_URL", "http://catalog:8000"),
    "cart": os.environ.get("CART_SERVICE_URL", "http://cart:8000"),
    "order": os.environ.get("ORDER_SERVICE_URL", "http://order:8000"),
    "payment": os.environ.get("PAYMENT_SERVICE_URL", "http://payment:8000"),
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    # Rate limiting lives at the edge — see proxy/throttling.py.
    "DEFAULT_THROTTLE_RATES": {
        "gateway": os.environ.get("THROTTLE_GATEWAY", "120/min"),
        "login": os.environ.get("THROTTLE_LOGIN", "10/min"),
    },
}

# JWT verification. The gateway validates tokens the auth-service signed, so it
# must share the SAME signing key (HS256 is symmetric). Configured via env and
# kept identical in both services' .env files.
JWT_SIGNING_KEY = os.environ.get("JWT_SIGNING_KEY", "dev-jwt-signing-key-change-me")
SIMPLE_JWT = {
    "SIGNING_KEY": JWT_SIGNING_KEY,
    "ALGORITHM": "HS256",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "gateway",
    "DESCRIPTION": "Public API gateway.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
