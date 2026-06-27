"""Tests for public browsing, admin CRUD, caching, and internal stock APIs."""
import pytest

from .factories import CategoryFactory, ProductFactory
from .models import Product

pytestmark = pytest.mark.django_db

PRODUCTS = "/api/catalog/products/"
ADMIN_PRODUCTS = "/api/catalog/admin/products/"
STOCK_CHECK = "/internal/stock/check/"
STOCK_DECREMENT = "/internal/stock/decrement/"


def test_list_returns_only_active_products(api):
    ProductFactory(slug="active-1", is_active=True)
    ProductFactory(slug="hidden-1", is_active=False)
    resp = api.get(PRODUCTS)
    assert resp.status_code == 200
    slugs = [p["slug"] for p in resp.data["results"]]
    assert "active-1" in slugs and "hidden-1" not in slugs


def test_filter_by_category_and_search(api):
    electronics = CategoryFactory(slug="electronics", name="Electronics")
    books = CategoryFactory(slug="books", name="Books")
    ProductFactory(slug="laptop", name="Laptop", category=electronics)
    ProductFactory(slug="novel", name="Great Novel", category=books)

    by_cat = api.get(PRODUCTS, {"category": "electronics"})
    assert [p["slug"] for p in by_cat.data["results"]] == ["laptop"]

    by_search = api.get(PRODUCTS, {"search": "Novel"})
    assert [p["slug"] for p in by_search.data["results"]] == ["novel"]


def test_retrieve_by_slug(api):
    ProductFactory(slug="widget", name="Widget")
    resp = api.get(f"{PRODUCTS}widget/")
    assert resp.status_code == 200
    assert resp.data["slug"] == "widget"


def test_admin_crud_requires_staff(api):
    cat = CategoryFactory()
    payload = {"name": "New", "price": "9.99", "stock_quantity": 5, "category": cat.id}
    # No identity headers -> anonymous -> 403 (or 401).
    assert api.post(ADMIN_PRODUCTS, payload, format="json").status_code in (401, 403)


def test_admin_create_succeeds_for_staff_and_invalidates_cache(api, staff_headers):
    cat = CategoryFactory()
    # Prime the public list cache (empty).
    assert api.get(PRODUCTS).data["count"] == 0
    resp = api.post(
        ADMIN_PRODUCTS,
        {"name": "Gizmo", "price": "12.50", "stock_quantity": 7, "category": cat.id},
        format="json",
        **staff_headers,
    )
    assert resp.status_code == 201
    assert resp.data["slug"] == "gizmo"  # slug auto-derived
    # Cache was invalidated by the write -> the new product shows up immediately.
    assert api.get(PRODUCTS).data["count"] == 1


def test_admin_rejects_non_positive_price(api, staff_headers):
    cat = CategoryFactory()
    resp = api.post(
        ADMIN_PRODUCTS,
        {"name": "Bad", "price": "0", "stock_quantity": 1, "category": cat.id},
        format="json",
        **staff_headers,
    )
    assert resp.status_code == 400
    assert "price" in resp.data["error"]["details"]


def test_stock_check_requires_internal_key(api):
    p = ProductFactory(stock_quantity=5)
    assert api.post(STOCK_CHECK, {"items": [{"product_id": p.id, "quantity": 1}]},
                    format="json").status_code == 403


def test_stock_check_reports_availability(api, internal_headers):
    p = ProductFactory(stock_quantity=3)
    resp = api.post(
        STOCK_CHECK,
        {"items": [{"product_id": p.id, "quantity": 5}]},
        format="json",
        **internal_headers,
    )
    assert resp.status_code == 200
    assert resp.data["ok"] is False
    assert resp.data["items"][0]["in_stock"] == 3


def test_stock_decrement_is_atomic_all_or_nothing(api, internal_headers):
    a = ProductFactory(slug="a", stock_quantity=10)
    b = ProductFactory(slug="b", stock_quantity=1)
    # b is short -> the whole request fails and a is NOT decremented.
    resp = api.post(
        STOCK_DECREMENT,
        {"items": [{"product_id": a.id, "quantity": 2}, {"product_id": b.id, "quantity": 5}]},
        format="json",
        **internal_headers,
    )
    assert resp.status_code == 409
    a.refresh_from_db()
    assert a.stock_quantity == 10  # untouched

    # Now a valid decrement succeeds.
    ok = api.post(
        STOCK_DECREMENT,
        {"items": [{"product_id": a.id, "quantity": 2}]},
        format="json",
        **internal_headers,
    )
    assert ok.status_code == 200
    a.refresh_from_db()
    assert a.stock_quantity == 8
