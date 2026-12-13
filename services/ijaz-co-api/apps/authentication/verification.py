from __future__ import annotations

import logging
import secrets
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.authentication.models import ApplicationUser, ContactVerificationChallenge
from apps.contracts.errors import ApiError, ErrorCode

logger = logging.getLogger("ijaz_co.operations")
CODE_LIFETIME = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_CODE_ATTEMPTS = 5


def dispatch_code(channel: str, destination: str, code: str) -> None:
    if channel == "email":
        sent = send_mail(
            "Your Ijaz & Co verification code",
            f"Your Ijaz & Co verification code is {code}. It expires in 10 minutes.",
            settings.DEFAULT_FROM_EMAIL,
            [destination],
            fail_silently=False,
        )
        if sent != 1:
            raise ApiError(
                ErrorCode.SERVICE_UNAVAILABLE, "The verification email could not be sent", 503
            )
        return

    account_sid = settings.SMS_TWILIO_ACCOUNT_SID
    auth_token = settings.SMS_TWILIO_AUTH_TOKEN
    from_number = settings.SMS_TWILIO_FROM_NUMBER
    if account_sid and auth_token and from_number:
        body = urlencode(
            {"To": destination, "From": from_number, "Body": f"Ijaz & Co verification code: {code}"}
        ).encode()
        request = Request(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
            data=body,
            headers={"Authorization": _basic_auth(account_sid, auth_token)},
        )
        try:
            with urlopen(request, timeout=10) as response:
                if response.status not in {200, 201}:
                    raise ApiError(
                        ErrorCode.SERVICE_UNAVAILABLE,
                        "The verification SMS could not be sent",
                        503,
                    )
        except (HTTPError, URLError, TimeoutError) as exc:
            logger.error("verification_sms_delivery_failed", extra={"reason": type(exc).__name__})
            raise ApiError(
                ErrorCode.SERVICE_UNAVAILABLE,
                "The verification SMS could not be sent",
                503,
            ) from exc
        return

    if settings.APP_ENV == "Development":
        logger.warning(
            "development_phone_verification_code",
            extra={"code": code, "destination_suffix": destination[-4:]},
        )
        return
    raise ApiError(
        ErrorCode.SERVICE_UNAVAILABLE,
        "Phone verification delivery is not configured",
        503,
    )


def _basic_auth(username: str, password: str) -> str:
    import base64

    encoded = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
    return f"Basic {encoded}"


def issue_code(
    user: ApplicationUser, purpose: str, *, delivery_channel: str | None = None
) -> None:
    channel = delivery_channel or (
        "email" if purpose == ContactVerificationChallenge.Purpose.EMAIL else "phone"
    )
    if channel not in {"email", "phone"}:
        raise ValueError("Verification codes must be sent by email or phone")
    now = timezone.now()
    with transaction.atomic():
        locked_user = ApplicationUser.objects.select_for_update().get(pk=user.pk)
        latest = (
            ContactVerificationChallenge.objects.select_for_update()
            .filter(user=locked_user, purpose=purpose, consumed_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if latest and latest.created_at > now - RESEND_COOLDOWN:
            raise ApiError(
                ErrorCode.RATE_LIMITED,
                "Wait a minute before requesting another verification code",
                429,
                {"retryAfterSeconds": int(RESEND_COOLDOWN.total_seconds())},
            )
        ContactVerificationChallenge.objects.filter(
            user=locked_user, purpose=purpose, consumed_at__isnull=True
        ).update(consumed_at=now)
        code = f"{secrets.randbelow(1_000_000):06d}"
        ContactVerificationChallenge.objects.create(
            user=locked_user,
            purpose=purpose,
            delivery_channel=channel,
            code_hash=make_password(code),
            expires_at=now + CODE_LIFETIME,
        )
        destination = locked_user.email if channel == "email" else locked_user.phone
        if not destination:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                "Add a valid contact address before requesting a code",
                422,
            )
        dispatch_code(channel, destination, code)


def verify_code(user: ApplicationUser, purpose: str, code: str) -> str:
    now = timezone.now()
    delivery_channel = "email"
    with transaction.atomic():
        challenge = (
            ContactVerificationChallenge.objects.select_for_update()
            .filter(user=user, purpose=purpose, consumed_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if not challenge or challenge.expires_at <= now or challenge.attempts >= MAX_CODE_ATTEMPTS:
            invalid = True
            matched = False
        else:
            delivery_channel = challenge.delivery_channel
            matched = check_password(code, challenge.code_hash)
        challenge_active = bool(
            challenge
            and challenge.expires_at > now
            and challenge.attempts < MAX_CODE_ATTEMPTS
        )
        if challenge_active and matched:
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            invalid = False
        elif challenge_active:
            challenge.attempts += 1
            challenge.save(update_fields=["attempts"])
            invalid = True
        if matched:
            if purpose == ContactVerificationChallenge.Purpose.EMAIL:
                ApplicationUser.objects.filter(pk=user.pk).update(email_verified=True)
                user.email_verified = True
            elif purpose == ContactVerificationChallenge.Purpose.PHONE:
                ApplicationUser.objects.filter(pk=user.pk).update(phone_verified=True)
                user.phone_verified = True
            elif purpose == ContactVerificationChallenge.Purpose.PASSWORD_RESET:
                invalid = False
                if delivery_channel == "phone":
                    ApplicationUser.objects.filter(pk=user.pk).update(phone_verified=True)
                    user.phone_verified = True
        if purpose == ContactVerificationChallenge.Purpose.PASSWORD_RESET and matched:
            ContactVerificationChallenge.objects.filter(
                user=user, purpose=purpose, consumed_at__isnull=True
            ).update(consumed_at=now)
    if invalid:
        raise ApiError(
            ErrorCode.VALIDATION_ERROR, "The verification code is invalid or expired", 422
        )
    return delivery_channel
