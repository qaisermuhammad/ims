from rest_framework import serializers

from apps.contracts.serializers import CursorPaginationQuerySerializer, StrictSerializer


class InventoryListQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)
    sku = serializers.CharField(required=False, max_length=64)
    barcode = serializers.CharField(required=False, max_length=64)
    unit = serializers.CharField(required=False, max_length=32)


class InventoryProductPathParamsSerializer(StrictSerializer):
    productId = serializers.UUIDField()


class StockAdjustmentRequestSerializer(StrictSerializer):
    quantity = serializers.DecimalField(max_digits=12, decimal_places=4)
    unit = serializers.CharField(min_length=1, max_length=32)
    reason = serializers.CharField(min_length=1, max_length=500)
