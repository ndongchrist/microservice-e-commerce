"""
Internal payment API (called only by the order-service).

Two endpoints mirroring Stripe:
  POST /internal/payments/intents/                 -> create_payment_intent
  POST /internal/payments/intents/<ref>/confirm/   -> confirm

Both require the internal key. create is idempotent on idempotency_key (the
order id), so a retried checkout never creates a second charge.
"""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.events import publish
from core.permissions import IsInternalService

from .models import Payment
from .processor import processor
from .serializers import ConfirmSerializer, CreateIntentSerializer, PaymentSerializer


class CreatePaymentIntentView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request):
        serializer = CreateIntentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Idempotency: return the existing payment if this key was seen before.
        existing = Payment.objects.filter(idempotency_key=data["idempotency_key"]).first()
        if existing:
            return Response(PaymentSerializer(existing).data, status=status.HTTP_200_OK)

        intent = processor.create_payment_intent(
            amount=data["amount"],
            currency=data["currency"],
            metadata={"order_id": data["order_id"]},
        )
        payment = Payment.objects.create(
            order_id=data["order_id"],
            amount=data["amount"],
            currency=data["currency"],
            status=Payment.REQUIRES_CONFIRMATION,
            provider_ref=intent["id"],
            idempotency_key=data["idempotency_key"],
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class ConfirmPaymentView(APIView):
    permission_classes = [IsInternalService]

    def post(self, request, provider_ref):
        payment = Payment.objects.filter(provider_ref=provider_ref).first()
        if payment is None:
            return Response(
                {"error": {"status_code": 404, "message": "Unknown payment intent.",
                           "details": None}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Already settled -> idempotent: return the current state.
        if payment.status in (Payment.SUCCEEDED, Payment.FAILED):
            return Response(PaymentSerializer(payment).data)

        serializer = ConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        method = serializer.validated_data["payment_method"]

        result = processor.confirm(provider_ref, method, payment.amount)
        payment.payment_method = method
        if result["status"] == "succeeded":
            payment.status = Payment.SUCCEEDED
            payment.save()
            publish("payment.succeeded", {
                "order_id": payment.order_id,
                "payment_id": payment.id,
                "amount": str(payment.amount),
            })
        else:
            payment.status = Payment.FAILED
            payment.error_message = result.get("error", "Payment failed.")
            payment.save()
            publish("payment.failed", {
                "order_id": payment.order_id,
                "payment_id": payment.id,
                "reason": payment.error_message,
            })
        return Response(PaymentSerializer(payment).data)
