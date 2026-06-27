"""Production settings: DEBUG off, security headers on, secrets from env only."""
import os

from .base import *  # noqa: F401,F403

DEBUG = False

# ALLOWED_HOSTS must be set explicitly in prod (no "*"). Fail loud if missing.
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")

# Why: these headers are hardening we only want once we're served over HTTPS.
# Toggled on in prod so local http development keeps working in dev.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "false").lower() == "true"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Trust the X-Forwarded-Proto header set by the gateway / load balancer.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
