from django.utils.text import slugify
from rest_framework import serializers

from .models import Category, Product


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class ProductSerializer(serializers.ModelSerializer):
    """Public, read-only representation with the category nested."""

    category = CategorySerializer(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "name", "slug", "description", "price", "stock_quantity",
            "is_active", "image_url", "category", "created_at", "updated_at",
        ]
        read_only_fields = fields


class ProductWriteSerializer(serializers.ModelSerializer):
    """Admin create/update. `slug` is derived from the name when omitted."""

    class Meta:
        model = Product
        fields = [
            "id", "name", "slug", "description", "price", "stock_quantity",
            "is_active", "image_url", "category",
        ]
        extra_kwargs = {"slug": {"required": False}}

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def create(self, validated_data):
        if not validated_data.get("slug"):
            validated_data["slug"] = slugify(validated_data["name"])
        return super().create(validated_data)


# --- internal stock endpoints (service-to-service) ---------------------------
class StockItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class StockRequestSerializer(serializers.Serializer):
    items = StockItemSerializer(many=True, allow_empty=False)
