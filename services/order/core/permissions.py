"""Permission for service-to-service ("internal") endpoints."""
from django.conf import settings
from rest_framework.permissions import BasePermission


class IsInternalService(BasePermission):
    """
    Allows only callers presenting the shared internal API key header
    (X-Internal-Key). Used for endpoints meant for service-to-service calls
    (e.g. order-service -> catalog stock decrement), never the public.

    Why a shared key on top of network isolation: defence in depth — the
    endpoint refuses traffic that didn't come from a service that knows the key,
    even if something else lands on the Docker network. (Production: per-service
    signed tokens / mTLS instead of one shared key.)
    """

    message = "This endpoint is internal to the platform."

    def has_permission(self, request, view):
        key = request.META.get("HTTP_X_INTERNAL_KEY")
        return bool(key) and key == settings.INTERNAL_API_KEY
