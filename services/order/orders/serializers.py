from rest_framework import serializers

from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["product_id", "product_name", "unit_price", "quantity", "line_total"]

    def get_line_total(self, obj):
        return str(obj.line_total)


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "user_id", "status", "total", "currency",
            "payment_ref", "items", "created_at",
        ]
        read_only_fields = fields


class CheckoutSerializer(serializers.Serializer):
    # Stripe-style token forwarded to the payment-service. "tok_decline" (or an
    # amount ending in .13) forces the decline path for demoing failures.
    payment_method = serializers.CharField(max_length=64, default="tok_visa")
