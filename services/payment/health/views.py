"""
Dependency-aware health endpoint.

Why: a process being "up" is not the same as it being "ready". Orchestrators,
the gateway, and our demo script need a cheap probe that actually confirms the
service can reach the things it depends on. We check the database and the cache
and return 200 only when every *required* component is reachable, 503 otherwise,
with a per-component breakdown to make debugging obvious.

Which checks run is controlled by env vars so the same code serves a stateful
service (DB + cache) and the stateless gateway (cache only).
"""
import os

from django.conf import settings
from django.core.cache import cache
from django.db import connections
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


def _check_database():
    try:
        connections["default"].cursor().execute("SELECT 1")
        return True, None
    except Exception as exc:  # noqa: BLE001 - surface any failure to the caller
        return False, str(exc)


def _check_cache():
    try:
        cache.set("__health__", "ok", 5)
        ok = cache.get("__health__") == "ok"
        return ok, None if ok else "unexpected cache value"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def _enabled(var):
    return os.environ.get(var, "true").lower() == "true"


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    components = {}
    healthy = True

    if _enabled("HEALTH_CHECK_DB"):
        ok, err = _check_database()
        components["database"] = "ok" if ok else f"error: {err}"
        healthy = healthy and ok

    if _enabled("HEALTH_CHECK_CACHE"):
        ok, err = _check_cache()
        components["cache"] = "ok" if ok else f"error: {err}"
        healthy = healthy and ok

    body = {
        "service": settings.SERVICE_NAME,
        "status": "healthy" if healthy else "unhealthy",
        "components": components,
    }
    code = status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
    return Response(body, status=code)
