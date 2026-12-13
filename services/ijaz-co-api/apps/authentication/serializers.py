from rest_framework import serializers

from apps.contracts.serializers import StrictSerializer


class RegisterRequestSerializer(StrictSerializer):
    name = serializers.CharField(min_length=1, max_length=160)
    phone = serializers.CharField(min_length=8, max_length=32)
    phoneCountry = serializers.RegexField(r"^[A-Z]{2}$")  # noqa: N815
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate(self, attrs):
        from apps.authentication.phone_numbers import normalize_phone

        attrs["phone"] = normalize_phone(attrs["phone"], attrs["phoneCountry"])
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class LoginRequestSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=1, max_length=128, trim_whitespace=False)

    def validate(self, attrs):
        attrs["email"] = attrs["email"].strip().casefold()
        return attrs


class ContactUpdateSerializer(StrictSerializer):
    currentPassword = serializers.CharField(
        required=False, max_length=128, trim_whitespace=False, write_only=True
    )  # noqa: N815
    name = serializers.CharField(min_length=1, max_length=160)
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(min_length=8, max_length=32)
    phoneCountry = serializers.RegexField(r"^[A-Z]{2}$")  # noqa: N815

    def validate(self, attrs):
        from apps.authentication.phone_numbers import normalize_phone

        attrs["phone"] = normalize_phone(attrs["phone"], attrs["phoneCountry"])
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class VerificationCodeSerializer(StrictSerializer):
    code = serializers.RegexField(r"^[0-9]{6}$")


class EmptyRequestSerializer(StrictSerializer):
    pass


class PasswordResetRequestSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254, required=False)
    phone = serializers.CharField(min_length=8, max_length=32, required=False)
    phoneCountry = serializers.RegexField(r"^[A-Z]{2}$", required=False, default="PK")  # noqa: N815

    def validate(self, attrs):
        phone = attrs.get("phone")
        email = attrs.get("email")
        if bool(phone) == bool(email):
            raise serializers.ValidationError(
                {"email": ["Provide either an email address or a phone number."]}
            )
        if phone:
            from apps.authentication.phone_numbers import normalize_phone

            attrs["phone"] = normalize_phone(phone, attrs["phoneCountry"])
        else:
            attrs["email"] = email.strip().lower()
        return attrs


class PasswordResetConfirmSerializer(PasswordResetRequestSerializer):
    code = serializers.RegexField(r"^[0-9]{6}$")
    newPassword = serializers.CharField(  # noqa: N815
        min_length=8, max_length=128, trim_whitespace=False
    )
