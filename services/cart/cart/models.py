"""
Cart domain owned by the cart-service.

Note `user_id` is a plain integer, NOT a foreign key — users live in the
auth-service's database, which cart cannot touch. Cart trusts the user id the
gateway forwards. The unit price is *snapshotted* onto the line item when it's
added, so a later catalog price change doesn't silently alter what's in someone's
cart.
"""
from decimal import Decimal

from django.db import models


class Cart(models.Model):
    # One active cart per user.
    user_id = models.PositiveIntegerField(unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart<user={self.user_id}>"

    @property
    def total(self):
        return sum(
            (item.line_total for item in self.items.all()), Decimal("0.00")
        )


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product_id = models.PositiveIntegerField()
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # A product appears at most once per cart (quantity captures multiples).
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product_id"], name="unique_product_per_cart"
            )
        ]

    @property
    def line_total(self):
        return self.unit_price * self.quantity
