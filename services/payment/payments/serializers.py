from rest_framework import serializers

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id", "order_id", "amount", "currency", "status",
            "provider", "provider_ref", "error_message", "created_at",
        ]
        read_only_fields = fields


class CreateIntentSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0.01)
    currency = serializers.CharField(max_length=3, default="usd")
    idempotency_key = serializers.CharField(max_length=128)


class ConfirmSerializer(serializers.Serializer):
    # Stripe-style token; "tok_decline" forces a decline (see processor).
    payment_method = serializers.CharField(max_length=64, default="tok_visa")
