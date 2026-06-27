"""
Async consumers (run by the order worker).

  process_order_created : the post-payment workflow — decrement stock in catalog,
                          mark the order confirmed, emit order.confirmed, and
                          enqueue a notification.
  on_payment_succeeded  : cross-service consumer of payment.succeeded (published
                          by the payment-service) — a stub notification.
  send_notification     : stub "send the customer an email/push" consumer.
"""
import logging

from celery import shared_task

from core import clients
from core.events import publish

from .models import Order

logger = logging.getLogger("events")


@shared_task(
    name="orders.tasks.process_order_created",
    bind=True,
    max_retries=5,
    default_retry_delay=5,
)
def process_order_created(self, order_id, user_id, items, total=None):
    # Decrement stock in catalog (the owner of stock). Retried on transient
    # catalog failures; the decrement endpoint itself is atomic.
    try:
        clients.decrement_stock(items)
    except clients.DownstreamError as exc:
        raise self.retry(exc=exc)

    order = Order.objects.filter(id=order_id).first()
    if order and order.status == Order.PAID:
        order.status = Order.CONFIRMED
        order.save(update_fields=["status"])
        publish("order.confirmed", {"order_id": order_id, "user_id": user_id})
        send_notification.delay(
            user_id=user_id,
            message=f"Your order #{order_id} is confirmed.",
        )
    return {"order_id": order_id, "status": "confirmed"}


@shared_task(name="orders.tasks.on_payment_succeeded")
def on_payment_succeeded(order_id, payment_id=None, amount=None):
    # Cross-service consumer: payment-service published payment.succeeded.
    logger.info(
        "NOTIFY payment received for order=%s payment=%s amount=%s",
        order_id, payment_id, amount,
    )
    return True


@shared_task(name="orders.tasks.send_notification")
def send_notification(user_id, message):
    # Stub: in production this calls an email/push service.
    logger.info("NOTIFY user=%s -> %s", user_id, message)
    return True
