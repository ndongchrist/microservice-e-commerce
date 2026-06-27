"""Shared fixtures for the order-service. Downstream services are mocked."""
import pytest
from rest_framework.test import APIClient

USER_ID = 7


@pytest.fixture(autouse=True)
def _no_broker(settings):
    # Unit tests must never publish to RabbitMQ; checkout still returns "paid",
    # the async confirmation is exercised separately in the live verification.
    settings.EVENTS_ENABLED = False


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def auth_headers():
    return {"HTTP_X_USER_ID": str(USER_ID), "HTTP_X_USER_EMAIL": "buyer@example.com"}


@pytest.fixture
def urls(settings):
    return {
        "cart": settings.CART_SERVICE_URL.rstrip("/"),
        "catalog": settings.CATALOG_SERVICE_URL.rstrip("/"),
        "payment": settings.PAYMENT_SERVICE_URL.rstrip("/"),
    }


@pytest.fixture
def mock_downstream(requests_mock, urls):
    """
    Wire up cart/catalog/payment mocks. Returns a callable to configure the
    cart contents and the payment outcome per test.
    """
    state = {"cleared": False}

    def _setup(cart_items=None, payment_status="succeeded", stock_ok=True):
        if cart_items is None:
            cart_items = [
                {"product_id": 1, "product_name": "Keyboard", "unit_price": "89.00", "quantity": 2},
            ]
        # cart read + clear
        requests_mock.get(
            f"{urls['cart']}/internal/cart/{USER_ID}/",
            json={"user_id": USER_ID, "items": cart_items, "total": "0"},
        )

        def _clear(request, context):
            state["cleared"] = True
            return {"ok": True}

        requests_mock.post(f"{urls['cart']}/internal/cart/{USER_ID}/clear/", json=_clear)
        # catalog stock check
        requests_mock.post(
            f"{urls['catalog']}/internal/stock/check/",
            json={"ok": stock_ok, "items": []},
        )
        # payment intent + confirm
        requests_mock.post(
            f"{urls['payment']}/internal/payments/intents/",
            json={"provider_ref": "pi_test123", "status": "requires_confirmation"},
        )
        requests_mock.post(
            f"{urls['payment']}/internal/payments/intents/pi_test123/confirm/",
            json={"status": payment_status, "error": "" if payment_status == "succeeded" else "declined"},
        )
        return state

    return _setup
