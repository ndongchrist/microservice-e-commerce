"""
Cart API (all user-scoped; identity comes from the gateway's X-User-Id) plus two
internal endpoints the order-service uses during checkout.

Adding/updating an item always re-validates availability against catalog and
snapshots catalog's current price + name onto the line.
"""
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.clients import CatalogUnavailable, check_stock
from core.permissions import IsInternalService

from .models import Cart, CartItem
from .serializers import AddItemSerializer, CartSerializer, UpdateItemSerializer


def _error(status_code, message):
    return Response(
        {"error": {"status_code": status_code, "message": message, "details": None}},
        status=status_code,
    )


def _validate_and_price(product_id, desired_quantity):
    """Ask catalog whether `desired_quantity` is available; return its line info.
    Returns (ok, info_or_error_response)."""
    try:
        result = check_stock([{"product_id": product_id, "quantity": desired_quantity}])
    except CatalogUnavailable:
        return False, _error(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Catalog service is unavailable."
        )
    info = result["items"][0]
    if not info["available"]:
        return False, _error(
            status.HTTP_400_BAD_REQUEST,
            f"Only {info['in_stock']} unit(s) available for product {product_id}.",
        )
    return True, info


class CartView(APIView):
    """GET the caller's cart (created on first access)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, _ = Cart.objects.get_or_create(user_id=request.user.id)
        return Response(CartSerializer(cart).data)


class CartItemsView(APIView):
    """POST: add a product (or increase its quantity) after a stock check."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data["product_id"]
        add_qty = serializer.validated_data["quantity"]

        cart, _ = Cart.objects.get_or_create(user_id=request.user.id)
        existing = cart.items.filter(product_id=product_id).first()
        desired = (existing.quantity if existing else 0) + add_qty

        ok, info = _validate_and_price(product_id, desired)
        if not ok:
            return info

        if existing:
            existing.quantity = desired
            existing.unit_price = info["unit_price"]
            existing.product_name = info["name"]
            existing.save()
        else:
            cart.items.create(
                product_id=product_id,
                quantity=desired,
                unit_price=info["unit_price"],
                product_name=info["name"],
            )
        cart.save()  # bump updated_at
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):
    """PATCH: set an item's quantity. DELETE: remove the item."""

    permission_classes = [IsAuthenticated]

    def _get_cart(self, request):
        return get_object_or_404(Cart, user_id=request.user.id)

    def patch(self, request, product_id):
        cart = self._get_cart(request)
        item = get_object_or_404(CartItem, cart=cart, product_id=product_id)
        serializer = UpdateItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_qty = serializer.validated_data["quantity"]

        ok, info = _validate_and_price(product_id, new_qty)
        if not ok:
            return info

        item.quantity = new_qty
        item.unit_price = info["unit_price"]
        item.save()
        cart.save()
        return Response(CartSerializer(cart).data)

    def delete(self, request, product_id):
        cart = self._get_cart(request)
        item = get_object_or_404(CartItem, cart=cart, product_id=product_id)
        item.delete()
        cart.save()
        return Response(CartSerializer(cart).data)


class CartClearView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        cart, _ = Cart.objects.get_or_create(user_id=request.user.id)
        cart.items.all().delete()
        cart.save()
        return Response(CartSerializer(cart).data)


# --- internal endpoints (order-service uses these during checkout) -----------
class InternalCartView(APIView):
    permission_classes = [IsInternalService]

    def get(self, request, user_id):
        cart = Cart.objects.filter(user_id=user_id).first()
        if cart is None:
            return Response({"user_id": user_id, "items": [], "total": "0.00"})
        return Response(CartSerializer(cart).data)


class InternalCartClearView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request, user_id):
        cart = Cart.objects.filter(user_id=user_id).first()
        if cart:
            cart.items.all().delete()
            cart.save()
        return Response({"ok": True})
