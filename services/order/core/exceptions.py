"""
Uniform error responses across the API.

Why: clients (and the gateway) should see one predictable error shape no matter
which exception fired. We wrap DRF's default handler and re-package its output
into a single envelope:

    {"error": {"status_code": 400, "message": "...", "details": {...}}}

(Identical to the auth-service handler — kept per-service for now so each
service stays independently deployable; consolidated only if it ever diverges.)
"""
from rest_framework.views import exception_handler as drf_exception_handler


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and set(data.keys()) == {"detail"}:
        message = str(data["detail"])
        details = None
    else:
        message = "Request could not be processed."
        details = data

    response.data = {
        "error": {
            "status_code": response.status_code,
            "message": message,
            "details": details,
        }
    }
    return response
