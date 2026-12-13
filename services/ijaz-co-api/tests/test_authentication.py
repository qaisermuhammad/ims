import re
import secrets
from unittest.mock import Mock

import pytest
from azure.storage.blob import BlobServiceClient
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.authentication.models import ContactVerificationChallenge
from apps.contracts.providers import (
    AzuriteBlobClientProvider,
    ManagedIdentityBlobClientProvider,
    create_blob_client_provider,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_authentication_throttles() -> None:
    cache.clear()


def test_registration_hashes_password_and_returns_a_short_lived_jwt() -> None:
    client = APIClient()
    password = secrets.token_urlsafe(24)
    phone = f"+92300{secrets.randbelow(10**7):07d}"
    email = f"test-{secrets.token_hex(8)}@example.test"

    response = client.post(
        "/api/auth/register",
        {
            "name": "Test Account",
            "phone": phone,
            "phoneCountry": "PK",
            "email": email,
            "password": password,
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["tokenType"] == "Bearer"
    assert 0 < response.data["expiresIn"] <= 900
    user = get_user_model().objects.get(phone=phone)
    assert user.password != password
    assert user.check_password(password)
    challenge = ContactVerificationChallenge.objects.get(
        user=user, purpose=ContactVerificationChallenge.Purpose.EMAIL
    )
    assert not user.email_verified
    code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
    assert check_password(code, challenge.code_hash)

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['accessToken']}")
    verified = client.post("/api/auth/email-verification/confirm", {"code": code}, format="json")
    assert verified.status_code == 200
    assert verified.data["user"]["emailVerified"] is True
    current = client.get("/api/auth/me")
    assert current.status_code == 200
    assert current.data["user"]["phone"] == phone
    assert current.data["user"]["email"] == email
    assert client.get("/api/inventory").status_code == 403


def test_duplicate_registration_and_invalid_bearer_are_standardized() -> None:
    client = APIClient()
    password = secrets.token_urlsafe(24)
    phone = f"+92300{secrets.randbelow(10**7):07d}"
    payload = {
        "name": "Test Account",
        "phone": phone,
        "phoneCountry": "PK",
        "email": f"test-{secrets.token_hex(8)}@example.test",
        "password": password,
    }
    assert client.post("/api/auth/register", payload, format="json").status_code == 201
    duplicate = client.post("/api/auth/register", payload, format="json")
    assert duplicate.status_code == 409
    assert duplicate.data["error"]["code"] == "CONFLICT"
    duplicate_email = client.post(
        "/api/auth/register",
        {
            **payload,
            "phone": f"+92301{secrets.randbelow(10**7):07d}",
            "email": payload["email"].upper(),
        },
        format="json",
    )
    assert duplicate_email.status_code == 409

    client.credentials(HTTP_AUTHORIZATION="Bearer invalid.jwt.token")
    rejected = client.get("/api/auth/me")
    assert rejected.status_code == 401
    assert rejected.data["error"]["code"] == "UNAUTHORIZED"
    assert set(rejected.data["error"]) == {"code", "message", "details"}


def test_verified_email_can_reset_password_with_one_time_code() -> None:
    client = APIClient()
    phone = f"+92300{secrets.randbelow(10**7):07d}"
    email = f"reset-{secrets.token_hex(8)}@example.test"
    original_password = "Original-Password-2026!"
    registered = client.post(
        "/api/auth/register",
        {
            "name": "Reset Test",
            "phone": phone,
            "phoneCountry": "PK",
            "email": email,
            "password": original_password,
        },
        format="json",
    )
    assert registered.status_code == 201
    user = get_user_model().objects.get(phone=phone)
    email_code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
    client.force_authenticate(user)
    assert (
        client.post(
            "/api/auth/email-verification/confirm", {"code": email_code}, format="json"
        ).status_code
        == 200
    )
    user.refresh_from_db()
    assert user.email_verified

    reset_client = APIClient()
    reset_requested = reset_client.post(
        "/api/auth/password-reset/request", {"email": email}, format="json"
    )
    assert reset_requested.status_code == 200
    assert len(mail.outbox) == 2
    reset_code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
    from apps.authentication.jwt_auth import issue_access_token

    old_token, _ = issue_access_token(user)
    new_password = "New-Password-2026!Secure"
    reset = reset_client.post(
        "/api/auth/password-reset/confirm",
        {"email": email, "code": reset_code, "newPassword": new_password},
        format="json",
    )
    assert reset.status_code == 200, reset.data
    stale_session = APIClient()
    stale_session.credentials(HTTP_AUTHORIZATION=f"Bearer {old_token}")
    assert stale_session.get("/api/auth/me").status_code == 401
    assert not get_user_model().objects.get(pk=user.pk).check_password(original_password)
    assert (
        reset_client.post(
            "/api/auth/login",
            {"email": email, "password": new_password},
            format="json",
        ).status_code
        == 200
    )


def test_account_with_email_can_reset_by_registered_phone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.authentication import verification

    sent_codes: list[tuple[str, str]] = []
    monkeypatch.setattr(
        verification,
        "dispatch_code",
        lambda channel, _destination, code: sent_codes.append((channel, code)),
    )
    phone = "+923001234567"
    old_password = "Legacy-Password-2026!"
    new_password = "Recovered-Password-2026!"
    user = get_user_model().objects.create_user(
        phone=phone,
        password=old_password,
        name="Legacy Owner",
        email="reset-owner@example.test",
        roles=["admin"],
        is_staff=True,
        is_superuser=True,
    )
    client = APIClient()

    requested = client.post(
        "/api/auth/password-reset/request",
        {"phone": "0300 1234567", "phoneCountry": "PK"},
        format="json",
    )
    assert requested.status_code == 200
    assert sent_codes[0][0] == "phone"
    reset = client.post(
        "/api/auth/password-reset/confirm",
        {
            "phone": phone,
            "phoneCountry": "PK",
            "code": sent_codes[0][1],
            "newPassword": new_password,
        },
        format="json",
    )

    user.refresh_from_db()
    assert reset.status_code == 200
    assert user.check_password(new_password)
    assert user.phone_verified


def test_registration_rejects_invalid_country_phone_and_missing_contacts() -> None:
    client = APIClient()
    response = client.post(
        "/api/auth/register",
        {
            "name": "Invalid Phone",
            "phone": "0300123",
            "phoneCountry": "PK",
            "email": "invalid-phone@example.test",
            "password": "Strong-Password-2026!",
        },
        format="json",
    )
    assert response.status_code == 422
    missing_email = client.post(
        "/api/auth/register",
        {
            "name": "No Email",
            "phone": "+923001234567",
            "phoneCountry": "PK",
            "password": "Strong-Password-2026!",
        },
        format="json",
    )
    assert missing_email.status_code == 422


def test_login_requires_registered_email_and_password() -> None:
    password = "Strong-Password-2026!"
    phone = "+923001234567"
    email = "email-login@example.test"
    user = get_user_model().objects.create_user(
        phone=phone,
        password=password,
        name="Email Login",
        email=email,
        phone_country="PK",
        roles=["customer"],
    )
    client = APIClient()

    email_login = client.post(
        "/api/auth/login", {"email": email.upper(), "password": password}, format="json"
    )
    phone_login = client.post(
        "/api/auth/login",
        {"phone": "0300 1234567", "phoneCountry": "PK", "password": password},
        format="json",
    )

    assert email_login.status_code == 200
    assert email_login.data["user"]["userId"] == str(user.pk)
    assert phone_login.status_code == 422
    assert phone_login.data["error"]["code"] == "VALIDATION_ERROR"


def test_login_rate_limit_returns_clear_retry_message() -> None:
    client = APIClient()
    payload = {
        "email": "rate-limit@example.test",
        "password": "not-the-password",
    }

    responses = [client.post("/api/auth/login", payload, format="json") for _ in range(6)]

    assert all(response.status_code == 401 for response in responses[:5])
    assert responses[5].status_code == 429
    assert responses[5].data["error"]["code"] == "RATE_LIMITED"
    assert "Try again in" in responses[5].data["error"]["message"]


def test_phone_verification_marks_the_contact_after_a_valid_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.authentication import verification

    sent_codes: list[str] = []
    monkeypatch.setattr(
        verification, "dispatch_code", lambda _channel, _destination, code: sent_codes.append(code)
    )
    user = get_user_model().objects.create_user(
        phone="+923001234567",
        password="Strong-Password-2026!",
        name="Phone Verification",
        email="phone-verification@example.test",
        phone_country="PK",
        roles=["customer"],
    )
    client = APIClient()
    client.force_authenticate(user)

    sent = client.post("/api/auth/phone-verification/request", {}, format="json")
    assert sent.status_code == 200
    verified = client.post(
        "/api/auth/phone-verification/confirm", {"code": sent_codes[0]}, format="json"
    )

    assert verified.status_code == 200
    assert verified.data["user"]["phoneVerified"] is True


def test_updating_contact_details_marks_changed_contacts_unverified() -> None:
    user = get_user_model().objects.create_user(
        phone="+923001234567",
        password="Strong-Password-2026!",
        name="Contact Update",
        email="old-contact@example.test",
        phone_country="PK",
        phone_verified=True,
        email_verified=True,
        roles=["customer"],
    )
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(
        "/api/auth/contacts",
        {
            "name": user.name,
            "email": "new-contact@example.test",
            "currentPassword": "Strong-Password-2026!",
            "phone": "+923331234567",
            "phoneCountry": "PK",
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data["user"]["emailVerified"] is False
    assert response.data["user"]["phoneVerified"] is False


def test_feature_routes_require_auth_but_catalog_is_public() -> None:
    client = APIClient()
    assert client.get("/api/inventory").status_code == 401
    assert client.get("/api/products").status_code == 200


def test_blob_provider_uses_emulator_only_for_development() -> None:
    assert isinstance(
        create_blob_client_provider("Development", "UseDevelopmentStorage=true", None),
        AzuriteBlobClientProvider,
    )
    assert isinstance(
        create_blob_client_provider("Production", None, "https://account.blob.core.windows.net"),
        ManagedIdentityBlobClientProvider,
    )
    assert isinstance(
        create_blob_client_provider("", None, "https://account.blob.core.windows.net"),
        ManagedIdentityBlobClientProvider,
    )
    with pytest.raises(RuntimeError, match="AZURE_STORAGE_ACCOUNT_URL"):
        create_blob_client_provider("Production", "UseDevelopmentStorage=true", None)


def test_azurite_provider_uses_an_api_version_supported_by_the_local_emulator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = Mock()
    from_connection_string = Mock(return_value=client)
    monkeypatch.setattr(BlobServiceClient, "from_connection_string", from_connection_string)

    provider = AzuriteBlobClientProvider("UseDevelopmentStorage=true")
    assert provider.get_client() is client

    from_connection_string.assert_called_once_with(
        "UseDevelopmentStorage=true",
        api_version="2025-11-05",
    )
