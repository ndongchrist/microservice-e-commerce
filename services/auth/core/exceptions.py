"""
Uniform error responses across the API.

Why: clients (and the gateway) should see one predictable error shape no matter
which exception fired. We wrap DRF's default handler and re-package its output
into a single envelope:

    {"error": {"status_code": 400, "message": "...", "details": {...}}}

DRF's default handler already turns known exceptions (validation, auth,
permission, 404, throttling) into Responses; anything it returns None for is an
unhandled 500, which we leave to Django so it isn't silently masked.
"""
from rest_framework.views import exception_handler as drf_exception_handler


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    # A lone {"detail": "..."} is the common single-message case.
    if isinstance(data, dict) and set(data.keys()) == {"detail"}:
        message = str(data["detail"])
        details = None
    else:
        # Validation errors etc. — keep the field-level breakdown in `details`.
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
