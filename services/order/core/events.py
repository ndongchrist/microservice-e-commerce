"""
Event publishing for the order-service (Phase 7: real RabbitMQ via Celery).

`publish` logs the event and, when events are enabled, hands it to the broker by
sending the mapped Celery task. The consuming worker (this service's, or
another's by task name) picks it up asynchronously. EVENTS_ENABLED is turned off
in tests so unit tests never touch the broker.
"""
import logging

from django.conf import settings

logger = logging.getLogger("events")

# event name -> Celery task that handles it.
_EVENT_TASKS = {
    "order.created": "orders.tasks.process_order_created",
    # order.confirmed currently has no consumer — logged for the event catalog.
}


def publish(event_name, payload):
    logger.info("EVENT %s %s", event_name, payload)
    if not getattr(settings, "EVENTS_ENABLED", True):
        return
    task = _EVENT_TASKS.get(event_name)
    if not task:
        return
    from config.celery import app

    app.send_task(task, kwargs=payload)
