"""
Celery application for the order-service.

Why Celery + RabbitMQ: work that shouldn't block the checkout response —
decrementing stock, sending the confirmation notification, moving the order to
`confirmed` — is published as events to RabbitMQ and handled by a separate
worker process. The web request returns as soon as payment succeeds; the rest
happens asynchronously and can be retried on failure.
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("order")
# All CELERY_* settings come from Django settings.
app.config_from_object("django.conf:settings", namespace="CELERY")
# Discover tasks.py in installed apps (orders/tasks.py).
app.autodiscover_tasks()
