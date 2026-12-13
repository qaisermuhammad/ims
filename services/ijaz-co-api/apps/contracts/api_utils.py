from __future__ import annotations

import base64
import uuid
from collections.abc import Callable
from typing import Any

from rest_framework import serializers

from apps.contracts.errors import ApiError, ErrorCode


def validate_input(
    serializer_type: type[serializers.Serializer],
    data: object,
    *,
    status_code: int = 422,
) -> dict[str, Any]:
    serializer = serializer_type(data=data)
    if not serializer.is_valid():
        code = ErrorCode.VALIDATION_ERROR if status_code == 422 else ErrorCode.BAD_REQUEST
        message = (
            "Request validation failed"
            if status_code == 422
            else "Invalid query or path parameters"
        )
        raise ApiError(code, message, status_code, serializer.errors)
    return serializer.validated_data


def encode_cursor(value: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(str(value).encode("ascii")).decode("ascii").rstrip("=")


def decode_cursor(cursor: str | None) -> uuid.UUID | None:
    if not cursor:
        return None
    try:
        raw_cursor = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode("ascii")
        return uuid.UUID(raw_cursor)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(
            ErrorCode.BAD_REQUEST,
            "The pagination cursor is invalid",
            400,
            {"cursor": ["Invalid cursor value."]},
        ) from exc


def page_queryset(queryset: Any, query: dict[str, Any]) -> tuple[list[Any], str | None]:
    limit = query.get("limit", 20)
    cursor_id = decode_cursor(query.get("cursor"))
    if cursor_id:
        queryset = queryset.filter(pk__gt=cursor_id)
    rows = list(queryset.order_by("pk")[: limit + 1])
    next_cursor = encode_cursor(rows[limit - 1].pk) if len(rows) > limit else None
    return rows[:limit], next_cursor


def public_user(user: Any) -> dict[str, Any]:
    from apps.contracts.permissions import user_role

    role = user_role(user)
    return {
        "userId": str(user.pk),
        "userCode": user.user_code,
        "name": user.name,
        "phone": user.phone,
        "phoneCountry": user.phone_country,
        "phoneVerified": user.phone_verified,
        "email": user.email or "",
        "emailVerified": user.email_verified,
        "roles": [role] if role else [],
    }


def to_iso(value: Any) -> str:
    return value.isoformat() if value is not None else ""


def record_change(entity_type: str, entity_id: uuid.UUID, change_type: str, data: object) -> None:
    from apps.credit.models import ChangeRecord

    ChangeRecord.objects.create(
        entity_type=entity_type,
        entity_id=entity_id,
        change_type=change_type,
        data=data,
    )


def require_exists(getter: Callable[[], Any], resource: str) -> Any:
    result = getter()
    if result is None:
        raise ApiError(ErrorCode.NOT_FOUND, f"{resource} not found", 404)
    return result
