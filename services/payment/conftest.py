"""Shared fixtures for the payment-service."""
import pytest
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def _no_broker(settings):
    # Confirming a payment publishes an event; keep tests off the broker.
    settings.EVENTS_ENABLED = False


@pytest.fixture
def api():
    return APIClient()
