"""Order API: checkout (orchestrated) + list/retrieve my orders."""
import uuid

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Order
from .serializers import CheckoutSerializer, OrderSerializer
from .services import CheckoutError, checkout


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """List/retrieve the authenticated user's orders, plus a checkout action."""

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Users only ever see their own orders. prefetch avoids N+1 on items.
        return Order.objects.filter(
            user_id=self.request.user.id
        ).prefetch_related("items")

    @action(detail=False, methods=["post"])
    def checkout(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Idempotency-Key header makes checkout safe to retry. If the client
        # didn't send one we generate it (this single attempt is then unique).
        idempotency_key = request.headers.get("Idempotency-Key") or uuid.uuid4().hex

        try:
            order = checkout(
                user_id=request.user.id,
                idempotency_key=idempotency_key,
                payment_method=serializer.validated_data["payment_method"],
            )
        except CheckoutError as exc:
            return Response(
                {"error": {"status_code": exc.status_code, "message": exc.message,
                           "details": None}},
                status=exc.status_code,
            )

        body = OrderSerializer(order).data
        if order.status == Order.PAID:
            return Response(body, status=status.HTTP_201_CREATED)
        if order.status == Order.PAYMENT_FAILED:
            # 402 Payment Required — the order exists but the charge was declined.
            return Response(body, status=status.HTTP_402_PAYMENT_REQUIRED)
        return Response(body, status=status.HTTP_200_OK)
