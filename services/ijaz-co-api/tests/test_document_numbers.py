from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.authentication.numbering import next_number

pytestmark = pytest.mark.django_db


@override_settings(DOCUMENT_NUMBER_TIME_ZONE="Asia/Karachi")
def test_daily_numbers_use_business_date_and_independent_sequences():
    with patch(
        "apps.authentication.numbering.timezone.now",
        return_value=datetime(2026, 11, 10, 20, tzinfo=timezone.utc),
    ):
        assert next_number("RECEIPT") == "RECEIPT20261111-001"
        assert next_number("RECEIPT") == "RECEIPT20261111-002"
        assert next_number("PAYMENT") == "PAYMENT20261111-001"
    with patch(
        "apps.authentication.numbering.timezone.now",
        return_value=datetime(2026, 11, 11, 20, tzinfo=timezone.utc),
    ):
        assert next_number("RECEIPT") == "RECEIPT20261112-001"


def test_user_codes_are_unique_and_role_changes_preserve_identity():
    first = ApplicationUser.objects.create_user(
        email="one@example.test",
        phone="+923001234567",
        password="password-for-test",
        name="One",
        roles=["cashier"],
    )
    second = ApplicationUser.objects.create_user(
        email="two@example.test",
        phone="+923001234568",
        password="password-for-test",
        name="Two",
        roles=["cashier"],
    )
    assert first.user_code == "CASHIER01"
    assert second.user_code == "CASHIER02"
    identity = first.pk
    first.roles = ["inventory"]
    first.save(update_fields=["roles"])
    first.refresh_from_db()
    assert first.pk == identity
    assert first.user_code == "INVENTORY01"
    first.name = "Renamed"
    first.save(update_fields=["name"])
    assert first.user_code == "INVENTORY01"


def test_draft_number_endpoint_requires_staff_and_returns_distinct_reservations():
    client = APIClient()
    assert client.post("/api/document-numbers", {"kind": "RECEIPT"}, format="json").status_code in (
        401,
        403,
    )
    user = ApplicationUser.objects.create_user(
        email="user@example.test",
        phone="+923001234567",
        password="password-for-test",
        name="User",
        roles=["customer"],
    )
    client.force_authenticate(user)
    assert (
        client.post("/api/document-numbers", {"kind": "RECEIPT"}, format="json").status_code == 403
    )
    user.roles = ["accountant"]
    user.save(update_fields=["roles"])
    values = []
    for _ in range(2):
        response = client.post("/api/document-numbers", {"kind": "RECEIPT"}, format="json")
        assert response.status_code == 201
        values.append(response.data["number"])
    assert len(set(values)) == 2
    assert (
        client.post("/api/document-numbers", {"kind": "ARBITRARY"}, format="json").status_code
        == 422
    )


@override_settings(DOCUMENT_NUMBER_TIME_ZONE="Asia/Shanghai")
def test_numbering_matches_configured_local_day():
    with patch(
        "apps.authentication.numbering.timezone.now",
        return_value=datetime(2026, 11, 10, 16, tzinfo=timezone.utc),
    ):
        assert next_number("INVOICE") == "INVOICE20261111-001"
