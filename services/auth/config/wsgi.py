"""WSGI entrypoint used by gunicorn in the container."""
import os

from django.core.wsgi import get_wsgi_application

# Why: containers run with prod settings by default; compose overrides to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
