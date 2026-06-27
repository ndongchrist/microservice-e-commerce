"""
Payment records owned by the payment-service.

Shaped to mirror Stripe's PaymentIntent lifecycle so swapping the mock processor
for the real Stripe SDK later is mechanical. `idempotency_key` makes "create an
intent for this order" safe to retry without double-charging.
"""
from django.db import models


class Payment(models.Model):
    REQUIRES_CONFIRMATION = "requires_confirmation"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"
    STATUS_CHOICES = [
        (REQUIRES_CONFIRMATION, "Requires confirmation"),
        (SUCCEEDED, "Succeeded"),
        (FAILED, "Failed"),
        (CANCELED, "Canceled"),
    ]

    order_id = models.PositiveIntegerField(db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="usd")
    status = models.CharField(
        max_length=32, choices=STATUS_CHOICES, default=REQUIRES_CONFIRMATION
    )
    provider = models.CharField(max_length=32, default="mock")
    # Stripe-style intent id, e.g. "pi_abc123". Stable handle for confirm().
    provider_ref = models.CharField(max_length=64, unique=True, db_index=True)
    # Retrying create with the same key returns the existing payment.
    idempotency_key = models.CharField(max_length=128, unique=True)
    payment_method = models.CharField(max_length=64, blank=True)
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment<{self.provider_ref} {self.status}>"
