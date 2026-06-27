"""Shared pytest fixtures for the gateway."""
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken


@pytest.fixture(autouse=True)
def _locmem_cache(settings):
    # Throttling uses the cache; use locmem so tests don't need Redis and don't
    # leak throttle state between tests.
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def make_token():
    def _make(user_id=1, email="user@example.com", is_staff=False):
        token = AccessToken()
        token["user_id"] = user_id
        token["email"] = email
        token["is_staff"] = is_staff
        return str(token)

    return _make
