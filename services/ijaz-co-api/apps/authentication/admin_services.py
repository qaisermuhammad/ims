from __future__ import annotations

import logging
import uuid
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.authentication.models import ContactVerificationChallenge, UserAdministrationAudit
from apps.authentication.phone_numbers import normalize_phone
from apps.authentication.verification import issue_code
from apps.contracts.api_utils import page_queryset
from apps.contracts.errors import ApiError, ErrorCode
from apps.contracts.permissions import user_role
from apps.credit.models import CreditAccount
from apps.customers.models import Customer

logger = logging.getLogger("ijaz_co.operations")
EMPLOYEE_ROLES = {"cashier", "inventory", "procurement", "accountant"}


def staff_user_data(user: Any) -> dict[str, Any]:
    return {
        "userId": str(user.pk),
        "userCode": user.user_code,
        "name": user.name,
        "phone": user.phone,
        "phoneCountry": user.phone_country,
        "phoneVerified": user.phone_verified,
        "email": user.email or "",
        "emailVerified": user.email_verified,
        "role": user_role(user),
        "isActive": user.is_active,
    }


def list_staff_users(query: dict[str, Any]) -> dict[str, Any]:
    users = get_user_model().objects.all().order_by("name", "user_id")
    if query.get("q"):
        users = (
            users.filter(name__icontains=query["q"])
            | users.filter(phone__icontains=query["q"])
            | users.filter(email__icontains=query["q"])
        )
    rows, next_cursor = page_queryset(users, query)
    return {"items": [staff_user_data(user) for user in rows], "nextCursor": next_cursor}


def create_staff_user(payload: dict[str, Any], actor: Any = None) -> dict[str, Any]:
    user_model = get_user_model()

    def duplicate_contacts() -> dict[str, list[str]]:
        errors = {}
        if user_model.objects.filter(email__iexact=payload["email"].strip()).exists():
            errors["email"] = ["This email address is already registered. Use a different email."]
        if user_model.objects.filter(phone=payload["phone"].strip()).exists():
            errors["phone"] = ["This phone number is already registered. Use a different number."]
        return errors

    duplicates = duplicate_contacts()
    if duplicates:
        raise ApiError(ErrorCode.CONFLICT, "An account already uses these contact details.", 409,
                       duplicates)
    try:
        validate_password(payload["password"])
    except DjangoValidationError as exc:
        raise ApiError(
            ErrorCode.VALIDATION_ERROR,
            "Password does not meet security requirements",
            422,
            {"password": list(exc.messages)},
        ) from exc
    try:
        with transaction.atomic():
            user = user_model.objects.create_user(
                email=payload["email"].strip().casefold(),
                password=payload["password"],
                phone=payload["phone"].strip(),
                name=payload["name"].strip(),
                phone_country=payload["phoneCountry"],
                roles=[payload["role"]],
            )
            if actor:
                UserAdministrationAudit.objects.create(
                    actor=actor,
                    target=user,
                    action="created",
                    changed_fields=["name", "email", "phone", "role"],
                )
            issue_code(user, ContactVerificationChallenge.Purpose.EMAIL)
    except IntegrityError as exc:
        # Repeat after rollback to report a concurrent duplicate safely.
        raise ApiError(
            ErrorCode.CONFLICT, "The account could not be created. Check the contact details.",
            409, duplicate_contacts(),
        ) from exc
    logger.info(
        "operation_completed",
        extra={"operation": "createStaffUser", "user_id": str(user.pk), "role": payload["role"]},
    )
    return {"user": staff_user_data(user)}


def update_staff_user(user_id: uuid.UUID, payload: dict[str, Any], actor: Any) -> dict[str, Any]:
    user_model = get_user_model()
    try:
        with transaction.atomic():
            # Serialize owner changes in a consistent order, including concurrent deactivation.
            owners = list(
                user_model.objects.select_for_update().filter(is_superuser=True).order_by("pk")
            )
            target = user_model.objects.select_for_update().filter(pk=user_id).first()
            if not target:
                raise ApiError(ErrorCode.NOT_FOUND, "User not found", 404)
            before = staff_user_data(target)
            if "role" in payload and target.is_superuser:
                raise ApiError(
                    ErrorCode.FORBIDDEN, "Super-admin privileges are managed separately", 403
                )
            if payload.get("isActive") is False:
                if target.pk == actor.pk:
                    raise ApiError(
                        ErrorCode.CONFLICT, "You cannot deactivate your own account", 409
                    )
                if (
                    target.is_superuser
                    and target.is_active
                    and sum(u.is_active for u in owners) <= 1
                ):
                    raise ApiError(
                        ErrorCode.CONFLICT, "The last active super-admin must remain active", 409
                    )
            email = payload.get("email", target.email).strip().casefold()
            country = payload.get("phoneCountry", target.phone_country)
            phone = normalize_phone(payload.get("phone", target.phone), country)
            contact_changed = email != target.email or phone != target.phone
            access_changed = ("role" in payload and payload["role"] != user_role(target)) or (
                "isActive" in payload and payload["isActive"] != target.is_active
            )
            if contact_changed or access_changed:
                locked_actor = user_model.objects.get(pk=actor.pk)
                if not locked_actor.check_password(payload.get("adminPassword", "")):
                    raise ApiError(
                        ErrorCode.FORBIDDEN,
                        "Confirm your super-admin password for contact or access changes",
                        403,
                    )
            fields = []
            if "name" in payload:
                target.name = payload["name"].strip()
                fields.append("name")
            if email != target.email:
                target.email = email
                target.email_verified = False
                fields.extend(["email", "email_verified"])
            if phone != target.phone or country != target.phone_country:
                if phone != target.phone:
                    target.phone_verified = False
                target.phone = phone
                target.phone_country = country
                fields.extend(["phone", "phone_country", "phone_verified"])
            if "role" in payload:
                target.roles = [payload["role"]]
                target.is_staff = False
                fields.extend(["roles", "is_staff"])
            if "isActive" in payload:
                target.is_active = payload["isActive"]
                fields.append("is_active")
            if contact_changed or access_changed:
                target.token_version += 1
                fields.append("token_version")
                ContactVerificationChallenge.objects.filter(
                    user=target, consumed_at__isnull=True
                ).update(consumed_at=timezone.now())
            target.save(update_fields=fields)
            # Keep the linked profile consistent; preserve balances and historical receipts.
            Customer.objects.filter(user=target).update(
                name=target.name, email=target.email, phone=target.phone, updated_at=timezone.now()
            )
            if payload.get("role") == "customer":
                profile, _ = Customer.objects.get_or_create(
                    user=target,
                    defaults={"name": target.name, "email": target.email, "phone": target.phone},
                )
                CreditAccount.objects.get_or_create(
                    customer=profile,
                    defaults={"credit_limit": settings.CREDIT_RETAIL_LIMIT},
                )
            after = staff_user_data(target)
            changed = [field for field in before if before[field] != after[field]]
            if changed:
                UserAdministrationAudit.objects.create(
                    actor=actor,
                    target=target,
                    action="updated",
                    changed_fields=changed,
                    reason=payload.get("reason", ""),
                )
    except IntegrityError as exc:
        raise ApiError(
            ErrorCode.CONFLICT,
            "This email or phone belongs to another account or customer profile",
            409,
        ) from exc
    logger.info(
        "operation_completed",
        extra={
            "operation": "updateStaffUser",
            "user_id": str(target.pk),
            "actor_id": str(actor.pk),
        },
    )
    return {"user": staff_user_data(target)}


def deactivate_staff_user(user_id: uuid.UUID, actor: Any) -> dict[str, Any]:
    return update_staff_user(user_id, {"isActive": False}, actor)
