"""Cart tests: auth scoping, stock-validated add, update/remove/clear, internal API."""
import pytest

from .models import Cart

pytestmark = pytest.mark.django_db

CART = "/api/cart/"
ITEMS = "/api/cart/items/"


def test_cart_requires_authentication(api):
    # No gateway identity header -> not authenticated.
    assert api.get(CART).status_code in (401, 403)


def test_get_cart_creates_empty_cart(api, auth_headers):
    resp = api.get(CART, **auth_headers)
    assert resp.status_code == 200
    assert resp.data["items"] == []
    assert resp.data["total"] == "0.00"
    assert Cart.objects.filter(user_id=42).exists()


def test_add_item_validates_stock_and_snapshots_price(api, auth_headers, stock_ok):
    stock_ok(in_stock=10, unit_price="89.00", name="Mechanical Keyboard")
    resp = api.post(ITEMS, {"product_id": 2, "quantity": 3}, format="json", **auth_headers)
    assert resp.status_code == 201
    item = resp.data["items"][0]
    assert item["product_id"] == 2
    assert item["quantity"] == 3
    assert item["unit_price"] == "89.00"          # snapshotted from catalog
    assert item["product_name"] == "Mechanical Keyboard"
    assert resp.data["total"] == "267.00"          # 3 * 89.00


def test_add_same_product_accumulates_quantity(api, auth_headers, stock_ok):
    stock_ok(in_stock=10, unit_price="5.00")
    api.post(ITEMS, {"product_id": 1, "quantity": 2}, format="json", **auth_headers)
    resp = api.post(ITEMS, {"product_id": 1, "quantity": 3}, format="json", **auth_headers)
    assert resp.data["items"][0]["quantity"] == 5  # 2 + 3, single line


def test_add_item_rejected_when_insufficient_stock(api, auth_headers, stock_ok):
    stock_ok(in_stock=1)
    resp = api.post(ITEMS, {"product_id": 9, "quantity": 5}, format="json", **auth_headers)
    assert resp.status_code == 400
    assert "available" in resp.data["error"]["message"]


def test_update_quantity(api, auth_headers, stock_ok):
    stock_ok(in_stock=10, unit_price="5.00")
    api.post(ITEMS, {"product_id": 1, "quantity": 2}, format="json", **auth_headers)
    resp = api.patch(f"{ITEMS}1/", {"quantity": 4}, format="json", **auth_headers)
    assert resp.status_code == 200
    assert resp.data["items"][0]["quantity"] == 4


def test_remove_item_and_clear(api, auth_headers, stock_ok):
    stock_ok(in_stock=10, unit_price="5.00")
    api.post(ITEMS, {"product_id": 1, "quantity": 1}, format="json", **auth_headers)
    api.post(ITEMS, {"product_id": 2, "quantity": 1}, format="json", **auth_headers)
    after_remove = api.delete(f"{ITEMS}1/", **auth_headers)
    assert [i["product_id"] for i in after_remove.data["items"]] == [2]
    cleared = api.post("/api/cart/clear/", **auth_headers)
    assert cleared.data["items"] == []


def test_internal_cart_requires_key(api, auth_headers, stock_ok):
    stock_ok()
    api.post(ITEMS, {"product_id": 1, "quantity": 1}, format="json", **auth_headers)
    # Without the internal key, the internal endpoint is forbidden.
    assert api.get("/internal/cart/42/").status_code == 403


def test_internal_cart_returns_user_cart(api, auth_headers, internal_headers, stock_ok):
    stock_ok(in_stock=10, unit_price="5.00")
    api.post(ITEMS, {"product_id": 1, "quantity": 2}, format="json", **auth_headers)
    resp = api.get("/internal/cart/42/", **internal_headers)
    assert resp.status_code == 200
    assert resp.data["items"][0]["quantity"] == 2
    # And the order-service can clear it post-checkout.
    api.post("/internal/cart/42/clear/", **internal_headers)
    assert api.get("/internal/cart/42/", **internal_headers).data["items"] == []
