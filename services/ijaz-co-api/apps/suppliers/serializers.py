from __future__ import annotations

from decimal import Decimal

import phonenumbers
from rest_framework import serializers

from apps.contracts.serializers import (
    CursorPaginationQuerySerializer,
    PositiveMoneySerializerField,
    StrictSerializer,
)


class SupplierListQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)


class SupplierLedgerQuerySerializer(StrictSerializer):
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100, default=50)


class SupplierPathParamsSerializer(StrictSerializer):
    supplierId = serializers.UUIDField()


class CreateSupplierRequestSerializer(StrictSerializer):
    name = serializers.CharField(min_length=1, max_length=200)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=32)
    address = serializers.CharField(required=False, allow_blank=True, max_length=300)

    def validate_phone(self, value: str) -> str:
        if not value:
            return value
        try:
            number = phonenumbers.parse(value, None)
        except phonenumbers.NumberParseException as exc:
            raise serializers.ValidationError(
                "Include a valid country code, for example +92."
            ) from exc
        if not phonenumbers.is_valid_number(number):
            raise serializers.ValidationError("Enter a valid phone number with country code.")
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


class SupplierPurchaseLineSerializer(StrictSerializer):
    productId = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=4, min_value=Decimal("0.0001")
    )
    unitCost = PositiveMoneySerializerField()


class ReceiveSupplierPurchaseRequestSerializer(StrictSerializer):
    invoiceReference = serializers.CharField(min_length=1, max_length=64)
    items = SupplierPurchaseLineSerializer(many=True, min_length=1, max_length=100)

    def validate_items(self, items: list[dict[str, object]]) -> list[dict[str, object]]:
        product_ids = [item["productId"] for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError("Each product may appear only once per receipt.")
        return items


class SupplierPaymentRequestSerializer(StrictSerializer):
    amount = PositiveMoneySerializerField()
    method = serializers.ChoiceField(choices=("cash", "bank", "jazzcash"))
    reference = serializers.CharField(required=False, allow_blank=True, max_length=100)
