"""
Clients for the services the order-service orchestrates during checkout:
cart (read/clear), catalog (stock check/decrement), payment (intent/confirm).

All calls are service-to-service over the Docker network, authenticated with the
shared internal key. Network/HTTP failures surface as DownstreamError so the
checkout flow can translate them into a clean 503 rather than a 500.
"""
import requests
from django.conf import settings

TIMEOUT = (3.05, 10)


class DownstreamError(Exception):
    def __init__(self, service, message):
        super().__init__(f"{service}: {message}")
        self.service = service


def _headers():
    return {"X-Internal-Key": settings.INTERNAL_API_KEY}


def _post(service, url, json):
    try:
        resp = requests.post(url, json=json, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        raise DownstreamError(service, str(exc)) from exc


def _get(service, url):
    try:
        resp = requests.get(url, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        raise DownstreamError(service, str(exc)) from exc


# --- cart ---
def get_cart(user_id):
    url = f"{settings.CART_SERVICE_URL.rstrip('/')}/internal/cart/{user_id}/"
    return _get("cart", url)


def clear_cart(user_id):
    url = f"{settings.CART_SERVICE_URL.rstrip('/')}/internal/cart/{user_id}/clear/"
    return _post("cart", url, json={})


# --- catalog ---
def check_stock(items):
    url = f"{settings.CATALOG_SERVICE_URL.rstrip('/')}/internal/stock/check/"
    return _post("catalog", url, json={"items": items})


def decrement_stock(items):
    """Used by the async worker (Phase 7) after an order is paid."""
    url = f"{settings.CATALOG_SERVICE_URL.rstrip('/')}/internal/stock/decrement/"
    return _post("catalog", url, json={"items": items})


# --- payment ---
def create_payment_intent(order_id, amount, idempotency_key, currency="usd"):
    url = f"{settings.PAYMENT_SERVICE_URL.rstrip('/')}/internal/payments/intents/"
    return _post("payment", url, json={
        "order_id": order_id,
        "amount": amount,
        "currency": currency,
        "idempotency_key": idempotency_key,
    })


def confirm_payment(provider_ref, payment_method):
    url = (
        f"{settings.PAYMENT_SERVICE_URL.rstrip('/')}"
        f"/internal/payments/intents/{provider_ref}/confirm/"
    )
    return _post("payment", url, json={"payment_method": payment_method})
