import uuid

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser

pytestmark = pytest.mark.django_db


def client_for(role: str, *, is_superuser: bool = False) -> APIClient:
    user = ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="a-strong-test-password",
        name=f"{role.title()} Operator",
        roles=[role],
        is_staff=True,
        is_superuser=is_superuser,
    )
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_cashier_role_is_limited_to_point_of_sale_and_customer_work() -> None:
    cashier = client_for("cashier")
    assert cashier.get("/api/products/lookup?code=UNKNOWN").status_code == 404
    assert cashier.post("/api/pos/sales", {}, format="json").status_code == 422
    assert cashier.get("/api/customers").status_code == 200
    assert cashier.get("/api/inventory").status_code == 200
    assert cashier.patch(f"/api/inventory/{uuid.uuid4()}", {}, format="json").status_code == 403
    assert cashier.get("/api/credit/accounts").status_code == 403
    assert cashier.get("/api/suppliers").status_code == 403


def test_inventory_and_procurement_roles_have_distinct_stock_permissions() -> None:
    inventory = client_for("inventory")
    assert inventory.get("/api/inventory").status_code == 200
    assert inventory.patch(f"/api/inventory/{uuid.uuid4()}", {}, format="json").status_code == 422
    assert inventory.post("/api/pos/sales", {}, format="json").status_code == 403
    assert inventory.post("/api/suppliers", {}, format="json").status_code == 403

    procurement = client_for("procurement")
    assert procurement.get("/api/suppliers").status_code == 200
    assert procurement.post("/api/suppliers", {}, format="json").status_code == 422
    assert (
        procurement.post(f"/api/suppliers/{uuid.uuid4()}/purchases", {}, format="json").status_code
        == 422
    )
    assert (
        procurement.post(f"/api/suppliers/{uuid.uuid4()}/payments", {}, format="json").status_code
        == 403
    )


def test_accountant_can_manage_customer_and_supplier_payables_not_stock_receipts() -> None:
    accountant = client_for("accountant")
    assert accountant.get("/api/credit/accounts").status_code == 200
    assert accountant.get("/api/suppliers").status_code == 200
    assert accountant.get("/api/suppliers").status_code == 200
    assert (
        accountant.post(f"/api/suppliers/{uuid.uuid4()}/payments", {}, format="json").status_code
        == 422
    )
    assert (
        accountant.post(f"/api/suppliers/{uuid.uuid4()}/purchases", {}, format="json").status_code
        == 403
    )
    assert accountant.patch(f"/api/inventory/{uuid.uuid4()}", {}, format="json").status_code == 403


def test_superuser_and_legacy_staff_roles_map_to_owner_and_cashier_permissions() -> None:
    owner = client_for("admin", is_superuser=True)
    assert owner.get("/api/admin/users").status_code == 200
    assert owner.post("/api/suppliers", {}, format="json").status_code == 422
    assert owner.get("/api/auth/me").data["user"]["roles"] == ["owner"]

    legacy_staff = client_for("staff")
    assert legacy_staff.get("/api/products/lookup?code=UNKNOWN").status_code == 404
    assert legacy_staff.get("/api/suppliers").status_code == 403


def test_only_django_superusers_receive_owner_access() -> None:
    for role in ("owner", "admin"):
        ordinary_user = client_for(role)
        assert ordinary_user.get("/api/admin/users").status_code == 403
        assert ordinary_user.get("/api/credit/accounts").status_code == 403
