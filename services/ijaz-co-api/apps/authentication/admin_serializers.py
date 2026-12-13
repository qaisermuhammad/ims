from rest_framework import serializers

from apps.contracts.permissions import ROLE_CHOICES
from apps.contracts.serializers import CursorPaginationQuerySerializer, StrictSerializer

STAFF_ROLES = tuple(role for role in ROLE_CHOICES if role not in {"owner", "customer"})


class UserIdPathSerializer(StrictSerializer):
    userId = serializers.UUIDField()  # noqa: N815


class StaffUserQuerySerializer(CursorPaginationQuerySerializer):
    q = serializers.CharField(required=False, max_length=120)


class CreateStaffUserSerializer(StrictSerializer):
    name = serializers.CharField(min_length=1, max_length=160)
    phone = serializers.CharField(min_length=8, max_length=32)
    phoneCountry = serializers.RegexField(r"^[A-Z]{2}$")  # noqa: N815
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)
    role = serializers.ChoiceField(choices=STAFF_ROLES)

    def validate(self, attrs):
        from apps.authentication.phone_numbers import normalize_phone

        attrs["phone"] = normalize_phone(attrs["phone"], attrs["phoneCountry"])
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class UpdateStaffUserSerializer(StrictSerializer):
    name = serializers.CharField(min_length=1, max_length=160, required=False)
    role = serializers.ChoiceField(choices=(*STAFF_ROLES, "customer"), required=False)
    email = serializers.EmailField(max_length=254, required=False)
    phone = serializers.CharField(min_length=8, max_length=32, required=False)
    phoneCountry = serializers.RegexField(r"^[A-Z]{2}$", required=False)  # noqa: N815
    adminPassword = serializers.CharField(  # noqa: N815
        required=False, trim_whitespace=False, write_only=True, max_length=128
    )
    reason = serializers.CharField(required=False, max_length=300)
    isActive = serializers.BooleanField(required=False)  # noqa: N815

    def validate(self, attrs):
        if not set(attrs) - {"adminPassword", "reason"}:
            raise serializers.ValidationError("At least one user field must be provided.")
        return attrs


class DeactivateUserSerializer(StrictSerializer):
    adminPassword = serializers.CharField(  # noqa: N815
        min_length=1, max_length=128, trim_whitespace=False, write_only=True
    )
    reason = serializers.CharField(required=False, max_length=300)
