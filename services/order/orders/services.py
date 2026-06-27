"""
Checkout orchestration — the heart of the order-service.

Sequence:
  1. Idempotency: an existing order for (user, key) is returned as-is.
  2. Read the user's cart (cart-service, internal).
  3. Re-validate stock with catalog (stock can change between browsing & buying).
  4. Create the order (pending) + line items snapshotting cart prices.
  5. Create + confirm a payment intent (payment-service).
  6. On success: mark paid, emit `order.created`, clear the cart.
     On decline: mark payment_failed.

Why stock is decremented later (Phase 7), not here: decrementing is offloaded to
an async consumer of `order.created` (see brief). MVP tradeoff: there's a small
window between the stock re-check and the async decrement where concurrent
checkouts could oversell. Production answer = a reservation/saga pattern. The
synchronous re-check in step 3 keeps that window small.
"""
from decimal import Decimal

from django.db import transaction

from core import clients
from core.events import publish

from .models import Order, OrderItem


class CheckoutError(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def checkout(user_id, idempotency_key, payment_method):
    existing = Order.objects.filter(
        user_id=user_id, idempotency_key=idempotency_key
    ).first()
    if existing:
        return existing  # idempotent replay

    try:
        cart = clients.get_cart(user_id)
    except clients.DownstreamError:
        raise CheckoutError(503, "Cart service is unavailable.")

    items = cart.get("items", [])
    if not items:
        raise CheckoutError(400, "Your cart is empty.")

    stock_items = [
        {"product_id": i["product_id"], "quantity": i["quantity"]} for i in items
    ]
    try:
        stock = clients.check_stock(stock_items)
    except clients.DownstreamError:
        raise CheckoutError(503, "Catalog service is unavailable.")
    if not stock.get("ok"):
        raise CheckoutError(409, "One or more items are no longer in stock.")

    # Create the order + items atomically.
    with transaction.atomic():
        order = Order.objects.create(
            user_id=user_id, idempotency_key=idempotency_key, status=Order.PENDING
        )
        total = Decimal("0.00")
        for item in items:
            OrderItem.objects.create(
                order=order,
                product_id=item["product_id"],
                product_name=item["product_name"],
                unit_price=item["unit_price"],
                quantity=item["quantity"],
            )
            total += Decimal(str(item["unit_price"])) * item["quantity"]
        order.total = total
        order.save(update_fields=["total"])

    # Charge: create intent then confirm (Stripe-shaped).
    try:
        intent = clients.create_payment_intent(
            order.id, str(order.total), idempotency_key, currency=order.currency
        )
        result = clients.confirm_payment(intent["provider_ref"], payment_method)
    except clients.DownstreamError:
        # Order stays pending; caller can retry with the same idempotency key.
        raise CheckoutError(503, "Payment service is unavailable.")

    order.payment_ref = intent["provider_ref"]
    if result.get("status") == "succeeded":
        order.status = Order.PAID
        order.save(update_fields=["status", "payment_ref"])
        # Fire-and-forget downstream work (stock decrement, notifications, the
        # confirmed transition) happens via this event in Phase 7.
        publish("order.created", {
            "order_id": order.id,
            "user_id": user_id,
            "items": stock_items,
            "total": str(order.total),
        })
        try:
            clients.clear_cart(user_id)
        except clients.DownstreamError:
            pass  # cart will be re-synced on next view; non-fatal to the order
    else:
        order.status = Order.PAYMENT_FAILED
        order.save(update_fields=["status", "payment_ref"])

    return order
