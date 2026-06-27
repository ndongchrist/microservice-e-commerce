"""
Idempotent demo seed data.

Why idempotent: the demo script (and curious viewers) may run this more than
once. We key on slug with get_or_create so re-running never duplicates rows.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from catalog.models import Category, Product

CATALOG = {
    "Electronics": [
        ("Wireless Headphones", "29900", 50, "Over-ear, 30h battery."),
        ("Mechanical Keyboard", "8900", 120, "Hot-swappable, tactile switches."),
        ("USB-C Hub 7-in-1", "4500", 200, "HDMI, SD, 3x USB-A, PD passthrough."),
    ],
    "Books": [
        ("Designing Data-Intensive Applications", "5499", 75, "The DDIA classic."),
        ("The Pragmatic Programmer", "3999", 90, "20th anniversary edition."),
    ],
    "Home & Kitchen": [
        ("Pour-Over Coffee Maker", "2599", 0, "Glass carafe — currently out of stock."),
        ("Cast Iron Skillet 12in", "3499", 40, "Pre-seasoned."),
    ],
}


class Command(BaseCommand):
    help = "Seed the catalog with demo categories and products (idempotent)."

    def handle(self, *args, **options):
        created_products = 0
        for category_name, products in CATALOG.items():
            category, _ = Category.objects.get_or_create(
                slug=slugify(category_name),
                defaults={"name": category_name},
            )
            for name, price_cents, stock, description in products:
                _, created = Product.objects.get_or_create(
                    slug=slugify(name),
                    defaults={
                        "name": name,
                        "category": category,
                        # price stored as Decimal currency units (cents / 100).
                        "price": Decimal(price_cents) / 100,
                        "stock_quantity": stock,
                        "description": description,
                        "is_active": True,
                    },
                )
                created_products += int(created)
        self.stdout.write(
            self.style.SUCCESS(
                f"Catalog seeded. {Category.objects.count()} categories, "
                f"{Product.objects.count()} products ({created_products} new)."
            )
        )
