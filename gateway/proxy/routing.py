"""
The gateway's routing table.

Each rule maps a public path prefix to a downstream service and declares how much
authentication that prefix requires:

    "public" : no token needed (register, login, catalog browsing)
    "jwt"    : a valid access token required; identity forwarded downstream
    "staff"  : valid token AND is_staff (catalog admin)

Rules are matched in order, so put more specific prefixes first (e.g.
/api/catalog/admin before /api/catalog). Anything that matches no rule is a 404
at the gateway — downstream services are never blindly exposed. Paths starting
with /internal/ are always rejected: those are service-to-service only.
"""

PUBLIC = "public"
JWT = "jwt"
STAFF = "staff"

# (prefix, service-key, auth-level). service-key indexes settings.DOWNSTREAM_SERVICES.
ROUTES = [
    ("/api/auth/me", "auth", JWT),
    ("/api/auth/profile", "auth", JWT),
    ("/api/auth", "auth", PUBLIC),            # register, login, refresh
    ("/api/catalog/admin", "catalog", STAFF),
    ("/api/catalog", "catalog", PUBLIC),      # read-only browsing
    ("/api/cart", "cart", JWT),
    ("/api/orders", "order", JWT),
    ("/api/payments", "payment", JWT),
]

# Never proxied to the public — internal service-to-service surface.
BLOCKED_PREFIXES = ("/internal/",)


def resolve(path):
    """Return (service_key, auth_level) for a request path, or None if unroutable."""
    if path.startswith(BLOCKED_PREFIXES):
        return None
    for prefix, service, auth_level in ROUTES:
        if path == prefix or path.startswith(prefix + "/"):
            return service, auth_level
    return None
