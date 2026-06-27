"""
Event publishing for the payment-service (Phase 7: real RabbitMQ via Celery).

The payment-service publishes payment.succeeded / payment.failed. The
order-service's worker consumes payment.succeeded (task
`orders.tasks.on_payment_succeeded`) — a cross-service publish/consume over the
shared broker, decoupled by task name. EVENTS_ENABLED is off in tests.
"""
import logging

from django.conf import settings

logger = logging.getLogger("events")

_EVENT_TASKS = {
    "payment.succeeded": "orders.tasks.on_payment_succeeded",
    # payment.failed currently has no consumer — logged for the event catalog.
}


def publish(event_name, payload):
    logger.info("EVENT %s %s", event_name, payload)
    if not getattr(settings, "EVENTS_ENABLED", True):
        return
    task = _EVENT_TASKS.get(event_name)
    if not task:
        return
    from config.celery import app

    app.send_task(task, kwargs={
        "order_id": payload.get("order_id"),
        "payment_id": payload.get("payment_id"),
        "amount": payload.get("amount"),
    })
