"""Uniform error envelope (same shape every service uses)."""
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
