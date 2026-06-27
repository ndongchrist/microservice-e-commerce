"""Shared pytest fixtures for the cart-service."""
import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def auth_headers():
    # What the gateway forwards for an authenticated user (id=42).
    return {"HTTP_X_USER_ID": "42", "HTTP_X_USER_EMAIL": "buyer@example.com"}


@pytest.fixture
def internal_headers(settings):
    return {"HTTP_X_INTERNAL_KEY": settings.INTERNAL_API_KEY}


@pytest.fixture
def catalog_url(settings):
    return settings.CATALOG_SERVICE_URL.rstrip("/") + "/internal/stock/check/"


@pytest.fixture
def stock_ok(requests_mock, catalog_url):
    """Make catalog report everything in stock at a fixed price."""
    def _respond(in_stock=100, unit_price="19.99", name="Test Product"):
        def _json(request, context):
            items = request.json()["items"]
            return {
                "ok": True,
                "items": [
                    {
                        "product_id": it["product_id"],
                        "requested": it["quantity"],
                        "available": it["quantity"] <= in_stock,
                        "in_stock": in_stock,
                        "unit_price": unit_price,
                        "name": name,
                    }
                    for it in items
                ],
            }
        requests_mock.post(catalog_url, json=_json)
    return _respond
