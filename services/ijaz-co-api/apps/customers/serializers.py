from rest_framework import serializers

from apps.contracts.serializers import CursorPaginationQuerySerializer, StrictSerializer


class CustomersListQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)


class CreateCustomerRequestSerializer(StrictSerializer):
    name = serializers.CharField(min_length=1, max_length=160)
    phone = serializers.CharField(min_length=7, max_length=32)
    email = serializers.EmailField(required=False, allow_null=True, max_length=254)


class WholesaleBusinessDetailsSerializer(StrictSerializer):
    businessName = serializers.CharField(min_length=1, max_length=200)
    registrationNumber = serializers.CharField(
        required=False,
        allow_null=True,
        max_length=100,
    )
    address = serializers.CharField(required=False, allow_null=True, max_length=500)


class WholesaleReviewRequestSerializer(StrictSerializer):
    businessDetails = WholesaleBusinessDetailsSerializer()
    evidence = serializers.ListField(
        child=serializers.UUIDField(),
        min_length=1,
    )


class CustomerPathParamsSerializer(StrictSerializer):
    customerId = serializers.UUIDField()
