from rest_framework import serializers

from apps.contracts.serializers import (
    MoneySerializerField,
    OrderItemRequestSerializer,
    PositiveMoneySerializerField,
    StrictSerializer,
)


class CreateOrderRequestSerializer(StrictSerializer):
    customerId = serializers.UUIDField()
    items = OrderItemRequestSerializer(many=True, allow_empty=False)
    paymentMethod = serializers.ChoiceField(choices=("cash", "card", "bank_transfer", "credit"))


class OrderPathParamsSerializer(StrictSerializer):
    orderId = serializers.UUIDField()


class PosPaymentSerializer(StrictSerializer):
    method = serializers.ChoiceField(
        choices=("cash", "card", "bank_transfer", "credit", "easypaisa", "jazzcash", "raast")
    )
    amount = PositiveMoneySerializerField(required=False)
    reference = serializers.CharField(required=False, allow_null=True, max_length=160)
    cashReceived = MoneySerializerField(required=False, min_value=0)
    storeExcess = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if "cashReceived" in attrs and attrs["method"] != "cash":
            raise serializers.ValidationError(
                {"cashReceived": "Only cash payments accept cash received."}
            )
        if attrs.get("storeExcess") and attrs["method"] != "cash":
            raise serializers.ValidationError(
                {"storeExcess": "Only cash can be stored on account."}
            )
        if attrs["method"] == "bank_transfer" and not attrs.get("reference"):
            raise serializers.ValidationError(
                {"reference": "Enter the confirmed bank transfer reference."}
            )
        return attrs


class CreatePosSaleRequestSerializer(StrictSerializer):
    customerId = serializers.UUIDField(required=False, allow_null=True)
    items = OrderItemRequestSerializer(many=True, allow_empty=False)
    payment = PosPaymentSerializer()
    expectedTotal = MoneySerializerField(required=False, min_value=0)


class SyncOperationSerializer(StrictSerializer):
    idempotencyKey = serializers.UUIDField()
    type = serializers.CharField(min_length=1, max_length=64)
    payload = serializers.DictField()
    occurredAt = serializers.DateTimeField()


class SyncOperationsRequestSerializer(StrictSerializer):
    clientId = serializers.CharField(min_length=1, max_length=128)
    operations = SyncOperationSerializer(many=True, allow_empty=False, max_length=100)


class SyncChangesQuerySerializer(StrictSerializer):
    cursor = serializers.CharField(min_length=1, max_length=512)
