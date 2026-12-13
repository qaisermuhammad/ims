from decimal import Decimal

from rest_framework import serializers

from apps.contracts.serializers import (
    CursorPaginationQuerySerializer,
    PositiveMoneySerializerField,
    StrictSerializer,
)


class ProductListQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)
    unit = serializers.CharField(required=False, max_length=32)


class ProductLookupQuerySerializer(StrictSerializer):
    code = serializers.CharField(min_length=1, max_length=64)


class ProductPathParamsSerializer(StrictSerializer):
    productId = serializers.UUIDField()


class ProductImageSerializer(StrictSerializer):
    def validate_imageUrl(self, value):  # noqa: N802 - DRF hook matches the API field name
        if value and not value.lower().startswith("https://"):
            raise serializers.ValidationError("Product photos must use HTTPS.")
        return value


class CreateProductRequestSerializer(ProductImageSerializer):
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    imageUrl = serializers.URLField(required=False, allow_blank=True, max_length=1000)
    name = serializers.CharField(min_length=1, max_length=200)
    sku = serializers.CharField(min_length=1, max_length=64)
    barcode = serializers.CharField(required=False, allow_blank=True, max_length=64)
    unit = serializers.CharField(min_length=1, max_length=32)
    retailPrice = PositiveMoneySerializerField()
    wholesalePrice = PositiveMoneySerializerField()
    initialQuantity = serializers.DecimalField(
        max_digits=12, decimal_places=4, min_value=Decimal("0")
    )
    reorderPoint = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal("0"))


class UpdateProductRequestSerializer(ProductImageSerializer):
    name = serializers.CharField(required=False, min_length=1, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    imageUrl = serializers.URLField(required=False, allow_blank=True, max_length=1000)
    sku = serializers.CharField(required=False, min_length=1, max_length=64)
    barcode = serializers.CharField(required=False, allow_blank=True, max_length=64)
    retailPrice = PositiveMoneySerializerField(required=False)
    wholesalePrice = PositiveMoneySerializerField(required=False)
    quantity = serializers.DecimalField(
        required=False, max_digits=12, decimal_places=4, min_value=Decimal("0")
    )
    expectedQuantity = serializers.DecimalField(
        required=False, max_digits=12, decimal_places=4, min_value=Decimal("0")
    )
    reorderPoint = serializers.DecimalField(
        required=False, max_digits=12, decimal_places=4, min_value=Decimal("0")
    )
    reason = serializers.CharField(required=False, min_length=1, max_length=500)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Provide a product change.")
        if "quantity" in attrs and not attrs.get("reason"):
            raise serializers.ValidationError({"reason": "A stock correction reason is required."})
        if "quantity" in attrs and "expectedQuantity" not in attrs:
            raise serializers.ValidationError({"expectedQuantity": "Current stock is required."})
        return attrs
