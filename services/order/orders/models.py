"""
Order domain owned by the order-service.

Status lifecycle:
    pending ──pay──▶ paid ──confirm(async)──▶ confirmed
        │
        └──payment declined──▶ payment_failed

`(user_id, idempotency_key)` is unique so a retried checkout returns the same
order instead of creating a duplicate. Line items snapshot the price at order
time (orders are an immutable record of what was bought, for what).
"""
from django.db import models


class Order(models.Model):
    PENDING = "pending"
    PAID = "paid"
    CONFIRMED = "confirmed"
    PAYMENT_FAILED = "payment_failed"
    CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (PAID, "Paid"),
        (CONFIRMED, "Confirmed"),
        (PAYMENT_FAILED, "Payment failed"),
        (CANCELLED, "Cancelled"),
    ]

    user_id = models.PositiveIntegerField(db_index=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=PENDING, db_index=True
    )
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="usd")
    idempotency_key = models.CharField(max_length=128)
    payment_ref = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user_id", "idempotency_key"],
                name="unique_idempotency_per_user",
            )
        ]

    def __str__(self):
        return f"Order<{self.id} user={self.user_id} {self.status}>"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product_id = models.PositiveIntegerField()
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    @property
    def line_total(self):
        return self.unit_price * self.quantity
