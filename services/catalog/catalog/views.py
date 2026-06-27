"""
Catalog API:
  * public read-only product/category browsing (cached, filterable, searchable)
  * admin CRUD (requires a staff caller, forwarded by the gateway)
  * internal stock check/decrement for the order-service (atomic, key-protected)
"""
import json

from django.core.cache import cache
from django.db import transaction
from django.db.models import F
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.utils.encoders import JSONEncoder
from rest_framework.views import APIView

from core.cache import bump_cache_version, cache_version
from core.permissions import IsInternalService

from .filters import ProductFilter
from .models import Category, Product
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ProductWriteSerializer,
    StockRequestSerializer,
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Public catalog. Only active products; cached in Redis per query string."""

    serializer_class = ProductSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
    filterset_class = ProductFilter
    search_fields = ["name", "description"]
    ordering_fields = ["price", "created_at", "name"]

    def get_queryset(self):
        # select_related kills the N+1 that nesting the category would cause.
        return Product.objects.filter(is_active=True).select_related("category")

    def list(self, request, *args, **kwargs):
        # Cache the serialized JSON (not DRF's ReturnList, which isn't safely
        # picklable). The version prefix lets a single bump invalidate all keys.
        key = f"catalog:v{cache_version()}:list:{request.get_full_path()}"
        cached = cache.get(key)
        if cached is not None:
            return Response(json.loads(cached))
        response = super().list(request, *args, **kwargs)
        cache.set(key, json.dumps(response.data, cls=JSONEncoder), timeout=300)
        return response

    def retrieve(self, request, *args, **kwargs):
        key = f"catalog:v{cache_version()}:detail:{kwargs.get('slug')}"
        cached = cache.get(key)
        if cached is not None:
            return Response(json.loads(cached))
        response = super().retrieve(request, *args, **kwargs)
        cache.set(key, json.dumps(response.data, cls=JSONEncoder), timeout=300)
        return response


class AdminProductViewSet(viewsets.ModelViewSet):
    """Full CRUD for catalog managers. IsAdminUser reads the staff flag the
    gateway forwards. Every write bumps the cache version → readers see it."""

    queryset = Product.objects.select_related("category").all()
    serializer_class = ProductWriteSerializer
    permission_classes = [IsAdminUser]

    def perform_create(self, serializer):
        serializer.save()
        bump_cache_version()

    def perform_update(self, serializer):
        serializer.save()
        bump_cache_version()

    def perform_destroy(self, instance):
        instance.delete()
        bump_cache_version()


class StockCheckView(APIView):
    """Read-only availability check used by the order-service before charging."""

    permission_classes = [IsInternalService]

    @extend_schema(
        request=StockRequestSerializer,
        responses=OpenApiResponse(description="Per-item availability + unit price"),
    )
    def post(self, request):
        serializer = StockRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        items = serializer.validated_data["items"]

        products = {
            p.id: p
            for p in Product.objects.filter(id__in=[i["product_id"] for i in items])
        }
        results, all_ok = [], True
        for item in items:
            product = products.get(item["product_id"])
            available = bool(product) and product.is_active and (
                product.stock_quantity >= item["quantity"]
            )
            all_ok = all_ok and available
            results.append({
                "product_id": item["product_id"],
                "requested": item["quantity"],
                "available": available,
                "in_stock": product.stock_quantity if product else 0,
                "unit_price": str(product.price) if product else None,
                "name": product.name if product else None,
            })
        return Response({"ok": all_ok, "items": results})


class StockDecrementView(APIView):
    """
    Atomically decrement stock for a set of items. Used after a successful
    payment. select_for_update locks the rows so two concurrent checkouts can't
    oversell the same product. Returns 409 if any item is short (nothing is
    decremented in that case — all-or-nothing).
    """

    permission_classes = [IsInternalService]

    @extend_schema(request=StockRequestSerializer)
    def post(self, request):
        serializer = StockRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        items = serializer.validated_data["items"]

        with transaction.atomic():
            products = {
                p.id: p
                for p in Product.objects.select_for_update().filter(
                    id__in=[i["product_id"] for i in items]
                )
            }
            for item in items:
                product = products.get(item["product_id"])
                if not product or not product.is_active or (
                    product.stock_quantity < item["quantity"]
                ):
                    return Response(
                        {
                            "ok": False,
                            "error": f"Insufficient stock for product {item['product_id']}",
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
            for item in items:
                Product.objects.filter(id=item["product_id"]).update(
                    stock_quantity=F("stock_quantity") - item["quantity"]
                )

        bump_cache_version()
        return Response({"ok": True})
