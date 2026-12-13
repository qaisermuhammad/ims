from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction

pytestmark = pytest.mark.django_db


def test_superuser_command_requires_contacts_and_creates_email_login(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Unique-Bootstrap-Password-2026!")
    call_command(
        "createsuperuser", email="Owner@Example.test", phone="0300 1234567",
        name="Owner", interactive=False, stdout=StringIO(),
    )
    owner = get_user_model().objects.get()
    assert owner.email == "owner@example.test"
    assert owner.phone == "+923001234567"
    assert owner.roles == ["owner"]
    assert owner.is_superuser and owner.is_staff
    assert owner.check_password("Unique-Bootstrap-Password-2026!")


@pytest.mark.parametrize("email,phone", [
    ("", "+923001234567"), ("owner@example.test", ""),
    ("invalid", "+923001234567"), ("owner@example.test", "123"),
])
def test_manager_rejects_missing_or_invalid_contacts(email, phone):
    with pytest.raises((ValueError, ValidationError)):
        get_user_model().objects.create_user(email=email, phone=phone, password="Long-password!")
    assert not get_user_model().objects.exists()


@pytest.mark.parametrize("field", ["email", "phone"])
def test_database_rejects_blank_contact_even_when_validation_is_bypassed(field):
    values = {"email": "owner@example.test", "phone": "+923001234567", "name": "Owner"}
    values[field] = "   "
    with pytest.raises(IntegrityError), transaction.atomic():
        get_user_model().objects.create(**values)


def test_superuser_cannot_bypass_password_strength():
    with pytest.raises(ValidationError):
        get_user_model().objects.create_superuser(
            email="owner@example.test", phone="+923001234567", password="short", name="Owner",
        )
    assert not get_user_model().objects.exists()


def test_eight_character_password_can_register_and_sign_in_by_email():
    from rest_framework.test import APIClient

    client = APIClient()
    payload = {
        "name": "Customer", "email": "eight@example.test", "phone": "0300 1234567",
        "phoneCountry": "PK", "password": "K8!qZ2#r",
    }
    rejected = client.post("/api/auth/register", {**payload, "password": "K8!qZ2#"}, format="json")
    assert rejected.status_code == 422
    assert client.post("/api/auth/register", payload, format="json").status_code == 201
    assert client.post("/api/auth/login", {
        "email": payload["email"], "password": payload["password"],
    }, format="json").status_code == 200


def test_staff_and_password_reset_accept_eight_characters_but_reject_seven():
    from apps.authentication.admin_serializers import CreateStaffUserSerializer
    from apps.authentication.serializers import PasswordResetConfirmSerializer

    for password, expected in [("K8!qZ2#r", True), ("K8!qZ2#", False)]:
        staff = CreateStaffUserSerializer(data={
            "name": "Cashier", "email": "staff@example.test", "phone": "0300 1234567",
            "phoneCountry": "PK", "password": password, "role": "cashier",
        })
        reset = PasswordResetConfirmSerializer(data={
            "email": "staff@example.test", "code": "123456", "newPassword": password,
        })
        assert staff.is_valid() is expected
        assert reset.is_valid() is expected
