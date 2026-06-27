"""Load the Celery app on Django startup so events can be published."""
from .celery import app as celery_app

__all__ = ("celery_app",)
