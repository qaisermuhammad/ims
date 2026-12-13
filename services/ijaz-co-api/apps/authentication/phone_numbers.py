import phonenumbers
from phonenumbers import NumberParseException

from apps.contracts.errors import ApiError, ErrorCode


def normalize_phone(value: str, country: str) -> str:
    try:
        parsed = phonenumbers.parse(value.strip(), country.upper())
    except NumberParseException as exc:
        raise ApiError(
            ErrorCode.VALIDATION_ERROR,
            "Enter a valid phone number for the selected country",
            422,
            {"phone": ["Enter a valid phone number for the selected country."]},
        ) from exc
    if not phonenumbers.is_valid_number_for_region(parsed, country.upper()):
        raise ApiError(
            ErrorCode.VALIDATION_ERROR,
            "Enter a valid phone number for the selected country",
            422,
            {"phone": ["The number length or country code is not valid."]},
        )
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
