"""
Rate limiting at the edge.

Why at the gateway: it's the single public entry point, so one throttle here
protects every downstream service. We apply two limits (both backed by Redis):
  * a broad per-IP burst limit on all traffic
  * a tighter per-IP limit specifically on login, to blunt credential stuffing.
Rates are configurable via env (see settings).
"""
from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle


class GatewayRateThrottle(AnonRateThrottle):
    scope = "gateway"


class LoginRateThrottle(SimpleRateThrottle):
    scope = "login"

    def get_cache_key(self, request, view):
        # Only throttle the login endpoint; everything else skips this class.
        if request.path.rstrip("/") != "/api/auth/login":
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }
