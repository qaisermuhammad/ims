from rest_framework import serializers

from apps.contracts.serializers import (
    CursorPaginationQuerySerializer,
    PositiveMoneySerializerField,
    StrictSerializer,
)


class CreditAccountsQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)
    status = serializers.ChoiceField(
        choices=("current", "overdue", "blocked"),
        required=False,
    )


class AccountPathParamsSerializer(StrictSerializer):
    accountId = serializers.UUIDField()


class CreditPaymentRequestSerializer(StrictSerializer):
    amount = PositiveMoneySerializerField()
    method = serializers.ChoiceField(choices=("cash", "bank_transfer", "card", "jazzcash"))
    reference = serializers.CharField(required=False, allow_null=True, max_length=160)


class CreditLimitRequestSerializer(StrictSerializer):
    customerId = serializers.UUIDField()
    requestedLimit = PositiveMoneySerializerField()
    evidenceIds = serializers.ListField(
        child=serializers.UUIDField(),
        min_length=1,
    )


class RecoveryExportsQuerySerializer(CursorPaginationQuerySerializer):
    status = serializers.ChoiceField(
        choices=("pending_review", "reviewed", "exported"),
        required=False,
    )
