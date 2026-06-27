"""
JWT validation at the gateway.

Why here (and not downstream): the gateway is the trust boundary. It validates
the access token's signature and expiry ONCE, extracts the identity claims, and
forwards them as headers. Downstream services then trust those headers instead
of each re-implementing JWT validation. The gateway shares only the JWT signing
key with the auth-service (HS256 is symmetric), configured via env.
"""
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken


class InvalidToken(Exception):
    pass


def claims_from_authorization(header_value):
    """
    Validate a 'Bearer <token>' header and return the identity claims.
    Raises InvalidToken if missing/malformed/expired/forged.
    """
    if not header_value or not header_value.lower().startswith("bearer "):
        raise InvalidToken("Authorization header missing or not a Bearer token.")
    raw = header_value.split(" ", 1)[1].strip()
    try:
        token = AccessToken(raw)  # validates signature + expiry via SIMPLE_JWT
    except TokenError as exc:
        raise InvalidToken(str(exc)) from exc
    return {
        "user_id": token.get("user_id"),
        "email": token.get("email", ""),
        "is_staff": bool(token.get("is_staff", False)),
    }
