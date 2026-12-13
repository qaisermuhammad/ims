from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from rest_framework import serializers


class StrictSerializer(serializers.Serializer):
    """Reject undeclared input fields so request validation matches OpenAPI contracts."""

    def to_internal_value(self, data: object) -> dict[str, object]:
        if isinstance(data, Mapping):
            unknown_fields = set(data) - set(self.fields)
            if unknown_fields:
                errors = {str(name): ["Unknown field."] for name in sorted(unknown_fields)}
                raise serializers.ValidationError(errors)
        return super().to_internal_value(data)


class CursorPaginationQuerySerializer(StrictSerializer):
    cursor = serializers.CharField(required=False, allow_blank=False, max_length=512)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100, default=20)


class SalesDayQuerySerializer(StrictSerializer):
    date = serializers.DateField(required=False)


class UuidPathParamsSerializer(StrictSerializer):
    resource_id = serializers.UUIDField()


class OrderItemRequestSerializer(StrictSerializer):
    productId = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=12,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )


class ErrorDetailSerializer(StrictSerializer):
    code = serializers.ChoiceField(
        choices=(
            "VALIDATION_ERROR",
            "BAD_REQUEST",
            "NOT_FOUND",
            "CONFLICT",
            "UNAUTHORIZED",
            "FORBIDDEN",
            "INTERNAL_ERROR",
            "PAYLOAD_TOO_LARGE",
            "SERVICE_UNAVAILABLE",
        )
    )
    message = serializers.CharField(min_length=1)
    details = serializers.JSONField(allow_null=True)


class ErrorResponseSerializer(StrictSerializer):
    error = ErrorDetailSerializer()


class MoneySerializerField(serializers.DecimalField):
    def __init__(self, **kwargs: object) -> None:
        super().__init__(max_digits=15, decimal_places=2, **kwargs)


class PositiveMoneySerializerField(MoneySerializerField):
    def __init__(self, **kwargs: object) -> None:
        super().__init__(min_value=Decimal("0.01"), **kwargs)
