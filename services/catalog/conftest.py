"""Shared pytest fixtures for the catalog-service."""
import pytest
from django.test import override_settings
from rest_framework.test import APIClient

# Use a local-memory cache in tests so they don't depend on a running Redis and
# never see each other's cached pages.
pytestmark_cache = override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)


@pytest.fixture(autouse=True)
def _locmem_cache(settings):
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def staff_headers():
    # Mimics what the gateway forwards for an authenticated staff user.
    return {"HTTP_X_USER_ID": "1", "HTTP_X_USER_STAFF": "true"}


@pytest.fixture
def internal_headers(settings):
    return {"HTTP_X_INTERNAL_KEY": settings.INTERNAL_API_KEY}
