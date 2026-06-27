"""
Celery app for the payment-service.

The payment-service only *publishes* events (it runs no worker of its own); the
order-service's worker consumes them. A Celery app is all we need to push a
message onto RabbitMQ via send_task.
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("payment")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
