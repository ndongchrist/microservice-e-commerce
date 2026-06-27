"""
Downstream trust model.

The gateway authenticates each caller (validates the JWT) and forwards the
verified identity to downstream services as internal HTTP headers:

    X-User-Id, X-User-Email, X-User-Staff

Services behind the gateway do NOT re-validate the JWT — they trust these
headers because only the gateway can reach them (they listen on the Docker
network only). This is the simplest correct MVP approach. In production you'd
additionally secure this hop (mTLS or signed internal tokens) so a foothold
inside the network can't forge identity — see the README.
"""
from rest_framework import authentication


class GatewayUser:
    """A lightweight, database-less principal reconstructed from gateway headers.

    Downstream services don't have a users table — identity is owned by the
    auth-service — so we model the caller as a plain object that satisfies the
    bits DRF permissions look at (`is_authenticated`, `is_staff`, `id`)."""

    def __init__(self, user_id, email="", is_staff=False):
        self.id = user_id
        self.pk = user_id
        self.email = email
        self.is_staff = is_staff

    @property
    def is_authenticated(self):
        return True

    def __str__(self):
        return self.email or f"user:{self.id}"


class GatewayHeaderAuthentication(authentication.BaseAuthentication):
    USER_ID_HEADER = "HTTP_X_USER_ID"
    EMAIL_HEADER = "HTTP_X_USER_EMAIL"
    STAFF_HEADER = "HTTP_X_USER_STAFF"

    def authenticate(self, request):
        user_id = request.META.get(self.USER_ID_HEADER)
        if not user_id:
            return None  # anonymous — AllowAny endpoints still serve the request
        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return None
        email = request.META.get(self.EMAIL_HEADER, "")
        is_staff = request.META.get(self.STAFF_HEADER, "").lower() == "true"
        return (GatewayUser(user_id, email, is_staff), None)
