"""
Synchronous client for the catalog-service's internal stock API.

Why the cart calls catalog: stock is owned by catalog (database-per-service —
cart must never read catalog's DB). Before letting a user add an item, cart asks
catalog "is this available, and at what price?" and snapshots the returned price
into the cart line. The internal endpoint is reached service-to-service with the
shared X-Internal-Key.
"""
import requests
from django.conf import settings


class CatalogUnavailable(Exception):
    """Raised when catalog can't be reached or returns an error."""


def check_stock(items):
    """
    items: [{"product_id": int, "quantity": int}, ...]
    Returns catalog's response: {"ok": bool, "items": [{available, in_stock,
    unit_price, name, ...}]}.
    """
    url = settings.CATALOG_SERVICE_URL.rstrip("/") + "/internal/stock/check/"
    try:
        resp = requests.post(
            url,
            json={"items": items},
            headers={"X-Internal-Key": settings.INTERNAL_API_KEY},
            timeout=(3.05, 10),
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise CatalogUnavailable(str(exc)) from exc
    return resp.json()
