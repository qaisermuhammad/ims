from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from apps.authentication.jwt_auth import issue_access_token
from apps.authentication.models import ContactVerificationChallenge
from apps.authentication.verification import issue_code
from apps.contracts.api_utils import public_user
from apps.contracts.errors import ApiError, ErrorCode
from apps.credit.models import CreditAccount
from apps.customers.models import Customer

logger = logging.getLogger("ijaz_co.operations")


def register(payload: dict[str, Any]) -> dict[str, Any]:
    user_model = get_user_model()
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
                email=payload["email"],
                password=payload["password"],
                phone=payload["phone"],
                name=payload["name"],
                phone_country=payload["phoneCountry"],
                roles=["customer"],
            )
            customer = Customer.objects.select_for_update().filter(phone=user.phone).first()
            if customer and customer.user_id:
                raise ApiError(
                    ErrorCode.CONFLICT,
                    "A customer profile is already linked to this phone",
                    409,
                )
            if customer:
                customer.user = user
                customer.name = user.name
                customer.email = user.email
                customer.save(update_fields=["user", "name", "email", "updated_at"])
            else:
                customer = Customer.objects.create(
                    name=user.name, phone=user.phone, email=user.email, user=user
                )
            CreditAccount.objects.get_or_create(
                customer=customer,
                defaults={"credit_limit": settings.CREDIT_RETAIL_LIMIT},
            )
            issue_code(user, ContactVerificationChallenge.Purpose.EMAIL)
    except IntegrityError as exc:
        raise ApiError(
            ErrorCode.CONFLICT,
            "An account with this phone or email already exists",
            409,
        ) from exc
    logger.info("operation_completed", extra={"operation": "register", "user_id": str(user.pk)})
    return session_response(user)


def login(payload: dict[str, Any]) -> dict[str, Any]:
    user_model = get_user_model()
    valid_user = None
    failed = True
    now = timezone.now()
    with transaction.atomic():
        user = (
            user_model.objects.select_for_update()
            .filter(email__iexact=payload["email"], is_active=True)
            .first()
        )
        if user and (not user.login_locked_until or user.login_locked_until <= now):
            if user.check_password(payload["password"]):
                user.failed_login_attempts = 0
                user.login_locked_until = None
                user.save(update_fields=["failed_login_attempts", "login_locked_until"])
                valid_user = user
                failed = False
            else:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= 5:
                    backoff_seconds = min(900, 30 * (2 ** min(user.failed_login_attempts - 5, 5)))
                    user.login_locked_until = now + timedelta(seconds=backoff_seconds)
                user.save(update_fields=["failed_login_attempts", "login_locked_until"])
    if failed or valid_user is None:
        raise AuthenticationFailed("Invalid email or password")
    logger.info("operation_completed", extra={"operation": "login", "user_id": str(valid_user.pk)})
    return session_response(valid_user)


def get_current_user(user_id: uuid.UUID) -> dict[str, Any] | None:
    user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    return {"user": public_user(user)} if user else None


def update_contacts(user: Any, payload: dict[str, Any]) -> dict[str, Any]:
    user_model = get_user_model()
    try:
        with transaction.atomic():
            user = user_model.objects.select_for_update().get(pk=user.pk)
            phone_changed = user.phone != payload["phone"]
            email_changed = (user.email or "").casefold() != payload["email"].casefold()
            if phone_changed or email_changed:
                if not user.check_password(payload.get("currentPassword", "")):
                    raise ApiError(
                        ErrorCode.FORBIDDEN,
                        "Confirm your current password to change contact details",
                        403,
                    )
                user.token_version += 1
            user.name = payload["name"].strip()
            user.phone = payload["phone"]
            user.phone_country = payload["phoneCountry"]
            user.email = payload["email"]
            if phone_changed:
                user.phone_verified = False
            if email_changed:
                user.email_verified = False
            if phone_changed or email_changed:
                ContactVerificationChallenge.objects.filter(
                    user=user, consumed_at__isnull=True
                ).update(consumed_at=timezone.now())
            Customer.objects.filter(user=user).update(
                name=user.name, phone=user.phone, email=user.email, updated_at=timezone.now()
            )
            user.save(
                update_fields=[
                    "name",
                    "phone",
                    "phone_country",
                    "email",
                    "phone_verified",
                    "email_verified",
                    "token_version",
                ]
            )
    except IntegrityError as exc:
        raise ApiError(
            ErrorCode.CONFLICT, "That phone number or email is already in use", 409
        ) from exc
    return {"user": public_user(user)}


def request_contact_verification(user: Any, purpose: str) -> dict[str, str]:
    if purpose == ContactVerificationChallenge.Purpose.EMAIL:
        if not user.email:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Add an email address first", 422)
        if user.email_verified:
            raise ApiError(ErrorCode.CONFLICT, "This email address is already verified", 409)
    elif purpose == ContactVerificationChallenge.Purpose.PHONE:
        if not user.phone:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Add a phone number first", 422)
        if user.phone_verified:
            raise ApiError(ErrorCode.CONFLICT, "This phone number is already verified", 409)
    else:
        raise ApiError(ErrorCode.NOT_FOUND, "Verification purpose not found", 404)
    issue_code(user, purpose)
    return {"message": "A verification code has been sent"}


def confirm_contact_verification(user: Any, purpose: str, code: str) -> dict[str, Any]:
    if purpose not in {
        ContactVerificationChallenge.Purpose.EMAIL,
        ContactVerificationChallenge.Purpose.PHONE,
    }:
        raise ApiError(ErrorCode.NOT_FOUND, "Verification purpose not found", 404)
    from apps.authentication.verification import verify_code

    verify_code(user, purpose, code)
    user.refresh_from_db()
    return {"user": public_user(user)}


def request_password_reset(payload: dict[str, Any]) -> dict[str, str]:
    by_email = bool(payload.get("email"))
    identity = {"email__iexact": payload["email"]} if by_email else {"phone": payload["phone"]}
    user = get_user_model().objects.filter(**identity, is_active=True).first()
    if by_email and user and not user.email_verified:
        user = None
    if user:
        try:
            issue_code(
                user,
                ContactVerificationChallenge.Purpose.PASSWORD_RESET,
                delivery_channel="email" if by_email else "phone",
            )
        except ApiError as exc:
            if exc.http_status != 429:
                raise
    return {"message": "If the supplied contact matches an eligible account, a code has been sent"}


def confirm_password_reset(payload: dict[str, Any]) -> dict[str, str]:
    by_email = bool(payload.get("email"))
    identity = {"email__iexact": payload["email"]} if by_email else {"phone": payload["phone"]}
    user = get_user_model().objects.filter(**identity, is_active=True).first()
    if by_email and user and not user.email_verified:
        user = None
    if not user:
        raise ApiError(ErrorCode.VALIDATION_ERROR, "The reset request is invalid or expired", 422)
    try:
        validate_password(payload["newPassword"], user)
    except DjangoValidationError as exc:
        raise ApiError(
            ErrorCode.VALIDATION_ERROR,
            "Password does not meet security requirements",
            422,
            {"newPassword": list(exc.messages)},
        ) from exc
    from apps.authentication.verification import verify_code

    with transaction.atomic():
        user = get_user_model().objects.select_for_update().get(pk=user.pk)
        delivery_channel = verify_code(
            user, ContactVerificationChallenge.Purpose.PASSWORD_RESET, payload["code"]
        )
        user.set_password(payload["newPassword"])
        user.token_version += 1
        user.save(update_fields=["password", "token_version"])
        if delivery_channel == "phone" and not user.phone_verified:
            user.phone_verified = True
            user.save(update_fields=["phone_verified"])
        ContactVerificationChallenge.objects.filter(
            user=user,
            purpose=ContactVerificationChallenge.Purpose.PASSWORD_RESET,
            consumed_at__isnull=True,
        ).update(consumed_at=timezone.now())
    return {"message": "Password reset successfully"}


def session_response(user: Any) -> dict[str, Any]:
    token, expires_in = issue_access_token(user)
    return {
        "accessToken": token,
        "tokenType": "Bearer",
        "expiresIn": expires_in,
        "user": public_user(user),
    }
