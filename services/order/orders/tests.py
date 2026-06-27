"""Order-service tests: checkout orchestration, idempotency, decline path, scoping."""
import pytest

from .models import Order

pytestmark = pytest.mark.django_db

CHECKOUT = "/api/orders/checkout/"
ORDERS = "/api/orders/"


def test_checkout_requires_auth(api):
    assert api.post(CHECKOUT, {}, format="json").status_code in (401, 403)


def test_checkout_happy_path(api, auth_headers, mock_downstream):
    state = mock_downstream(payment_status="succeeded")
    resp = api.post(CHECKOUT, {"payment_method": "tok_visa"}, format="json", **auth_headers)
    assert resp.status_code == 201
    assert resp.data["status"] == "paid"
    assert resp.data["total"] == "178.00"           # 2 * 89.00
    assert resp.data["items"][0]["product_name"] == "Keyboard"
    assert resp.data["payment_ref"] == "pi_test123"
    assert state["cleared"] is True                  # cart cleared after payment


def test_checkout_empty_cart_is_400(api, auth_headers, mock_downstream):
    mock_downstream(cart_items=[])
    resp = api.post(CHECKOUT, {}, format="json", **auth_headers)
    assert resp.status_code == 400
    assert "empty" in resp.data["error"]["message"].lower()


def test_checkout_payment_declined_is_402(api, auth_headers, mock_downstream):
    mock_downstream(payment_status="failed")
    resp = api.post(CHECKOUT, {"payment_method": "tok_decline"}, format="json", **auth_headers)
    assert resp.status_code == 402
    assert resp.data["status"] == "payment_failed"
    # The order is still recorded (in payment_failed state).
    assert Order.objects.filter(id=resp.data["id"], status="payment_failed").exists()


def test_checkout_is_idempotent(api, auth_headers, mock_downstream):
    mock_downstream(payment_status="succeeded")
    headers = {**auth_headers, "HTTP_IDEMPOTENCY_KEY": "checkout-abc"}
    first = api.post(CHECKOUT, {}, format="json", **headers)
    second = api.post(CHECKOUT, {}, format="json", **headers)
    assert first.data["id"] == second.data["id"]     # same order returned
    assert Order.objects.count() == 1                # not duplicated


def test_list_orders_is_scoped_to_user(api, auth_headers, mock_downstream):
    mock_downstream(payment_status="succeeded")
    api.post(CHECKOUT, {}, format="json", **{**auth_headers, "HTTP_IDEMPOTENCY_KEY": "k1"})
    # Another user's order must not appear.
    Order.objects.create(user_id=999, idempotency_key="other", status="paid")
    resp = api.get(ORDERS, **auth_headers)
    assert resp.status_code == 200
    user_ids = {o["user_id"] for o in resp.data["results"]}
    assert user_ids == {7}
