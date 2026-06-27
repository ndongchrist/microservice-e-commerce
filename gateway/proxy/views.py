"""
The reverse proxy.

A single catch-all view that: resolves the target service from the path,
enforces the route's auth level, scrubs client-supplied identity headers (so a
caller can't forge X-User-* / X-Internal-Key), injects the verified identity +
correlation id, and forwards the request downstream with `requests`.

Note (MVP shortcut): forwarding is synchronous, so each in-flight proxied
request occupies a gunicorn worker until the downstream responds. Fine for the
demo; a production gateway would use async I/O (or a purpose-built proxy).
"""
import requests
from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import InvalidToken, claims_from_authorization
from .routing import JWT, STAFF, resolve
from .throttling import GatewayRateThrottle, LoginRateThrottle

# Headers we must not blindly forward (hop-by-hop / recomputed by `requests`).
HOP_BY_HOP = {
    "host", "content-length", "connection", "keep-alive", "transfer-encoding",
    "upgrade", "proxy-authenticate", "proxy-authorization", "te", "trailer",
}
# Identity headers a client must never set — only the gateway may.
PROTECTED_HEADERS = {"x-user-id", "x-user-email", "x-user-staff", "x-internal-key"}

CONNECT_TIMEOUT = 3.05
READ_TIMEOUT = 30


def _error(status_code, message):
    return Response(
        {"error": {"status_code": status_code, "message": message, "details": None}},
        status=status_code,
    )


class ProxyView(APIView):
    # We do our own JWT handling, so no DRF auth/permission gating here.
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [GatewayRateThrottle, LoginRateThrottle]

    def get(self, request, *a, **k):
        return self._proxy(request)

    def post(self, request, *a, **k):
        return self._proxy(request)

    def put(self, request, *a, **k):
        return self._proxy(request)

    def patch(self, request, *a, **k):
        return self._proxy(request)

    def delete(self, request, *a, **k):
        return self._proxy(request)

    def _proxy(self, request):
        path = request.path
        resolved = resolve(path)
        if resolved is None:
            return _error(status.HTTP_404_NOT_FOUND, "No route for this path.")
        service_key, auth_level = resolved

        # --- enforce the route's auth level -------------------------------
        identity = None
        if auth_level in (JWT, STAFF):
            try:
                identity = claims_from_authorization(
                    request.headers.get("Authorization")
                )
            except InvalidToken as exc:
                return _error(status.HTTP_401_UNAUTHORIZED, str(exc))
            if auth_level == STAFF and not identity["is_staff"]:
                return _error(status.HTTP_403_FORBIDDEN, "Staff access required.")

        # --- build forward headers ----------------------------------------
        fwd_headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in HOP_BY_HOP and k.lower() not in PROTECTED_HEADERS
        }
        if identity:
            fwd_headers["X-User-Id"] = str(identity["user_id"])
            fwd_headers["X-User-Email"] = identity["email"]
            fwd_headers["X-User-Staff"] = "true" if identity["is_staff"] else "false"
        fwd_headers["X-Request-Id"] = getattr(request, "request_id", "")

        target = settings.DOWNSTREAM_SERVICES[service_key].rstrip("/") + path
        query = request.META.get("QUERY_STRING", "")
        if query:
            target = f"{target}?{query}"

        # --- forward -------------------------------------------------------
        try:
            downstream = requests.request(
                method=request.method,
                url=target,
                headers=fwd_headers,
                data=request.body,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                allow_redirects=False,
            )
        except requests.exceptions.ConnectTimeout:
            return _error(status.HTTP_504_GATEWAY_TIMEOUT, f"{service_key} timed out.")
        except requests.exceptions.RequestException:
            return _error(status.HTTP_502_BAD_GATEWAY, f"{service_key} is unreachable.")

        # Pass the downstream response straight back to the client.
        response = HttpResponse(
            content=downstream.content,
            status=downstream.status_code,
            content_type=downstream.headers.get("Content-Type"),
        )
        return response
