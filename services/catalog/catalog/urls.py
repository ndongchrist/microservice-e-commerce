from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminProductViewSet,
    CategoryViewSet,
    ProductViewSet,
    StockCheckView,
    StockDecrementView,
)

# Public, read-only browsing.
public = DefaultRouter()
public.register("products", ProductViewSet, basename="product")
public.register("categories", CategoryViewSet, basename="category")

# Admin CRUD (staff only).
admin_router = DefaultRouter()
admin_router.register("products", AdminProductViewSet, basename="admin-product")

urlpatterns = [
    path("api/catalog/", include(public.urls)),
    path("api/catalog/admin/", include(admin_router.urls)),
    # Internal service-to-service endpoints (never routed publicly by the gateway).
    path("internal/stock/check/", StockCheckView.as_view(), name="stock-check"),
    path("internal/stock/decrement/", StockDecrementView.as_view(), name="stock-decrement"),
]
