"""Payment-service tests: intent creation, idempotency, success + decline paths."""
import pytest

from .models import Payment

pytestmark = pytest.mark.django_db

INTENTS = "/internal/payments/intents/"


@pytest.fixture
def internal_headers(settings):
    return {"HTTP_X_INTERNAL_KEY": settings.INTERNAL_API_KEY}


def _create(api, headers, order_id=1, amount="50.00", key="order-1"):
    return api.post(
        INTENTS,
        {"order_id": order_id, "amount": amount, "idempotency_key": key},
        format="json",
        **headers,
    )


def test_internal_key_required(api):
    assert _create(api, {}).status_code == 403


def test_create_intent(api, internal_headers):
    resp = _create(api, internal_headers)
    assert resp.status_code == 201
    assert resp.data["status"] == "requires_confirmation"
    assert resp.data["provider_ref"].startswith("pi_")


def test_create_is_idempotent(api, internal_headers):
    first = _create(api, internal_headers, key="order-42")
    second = _create(api, internal_headers, key="order-42")
    assert second.status_code == 200  # returned existing, not created
    assert first.data["provider_ref"] == second.data["provider_ref"]
    assert Payment.objects.count() == 1


def test_confirm_success(api, internal_headers):
    ref = _create(api, internal_headers, key="ok").data["provider_ref"]
    resp = api.post(
        f"{INTENTS}{ref}/confirm/", {"payment_method": "tok_visa"},
        format="json", **internal_headers,
    )
    assert resp.status_code == 200
    assert resp.data["status"] == "succeeded"


def test_confirm_decline_with_magic_token(api, internal_headers):
    ref = _create(api, internal_headers, key="bad").data["provider_ref"]
    resp = api.post(
        f"{INTENTS}{ref}/confirm/", {"payment_method": "tok_decline"},
        format="json", **internal_headers,
    )
    assert resp.status_code == 200
    assert resp.data["status"] == "failed"
    assert "declined" in resp.data["error_message"].lower()


def test_confirm_decline_with_magic_amount(api, internal_headers):
    # amount with .13 cents always declines.
    ref = _create(api, internal_headers, amount="12.13", key="unlucky").data["provider_ref"]
    resp = api.post(
        f"{INTENTS}{ref}/confirm/", {"payment_method": "tok_visa"},
        format="json", **internal_headers,
    )
    assert resp.data["status"] == "failed"
