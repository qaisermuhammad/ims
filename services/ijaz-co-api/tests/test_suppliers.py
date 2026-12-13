import uuid

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.catalog.models import Product
from apps.inventory.models import InventoryAdjustment, InventoryStock
from apps.suppliers.models import SupplierPayment, SupplierPurchase, SupplierPurchaseLine

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client() -> APIClient:
    staff = ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="a-strong-test-password",
        name="Procurement Staff",
        roles=["admin"],
        is_staff=True,
        is_superuser=True,
    )
    client = APIClient()
    client.force_authenticate(staff)
    return client


@pytest.fixture
def stock_product() -> Product:
    product = Product.objects.create(
        name="Basmati Rice",
        sku=f"RICE-{uuid.uuid4().hex[:8].upper()}",
        unit="kg",
        retail_price="440.00",
        wholesale_price="420.00",
    )
    InventoryStock.objects.create(product=product, quantity="0.6250", reorder_point="30.0000")
    return product


def create_supplier(client: APIClient) -> str:
    response = client.post(
        "/api/suppliers",
        {"name": "Lahore Grain Traders", "phone": "+923001234567"},
        format="json",
    )
    assert response.status_code == 201
    return response.data["supplier"]["supplierId"]


def test_receiving_purchase_updates_stock_and_payable_as_one_transaction(
    staff_client: APIClient, stock_product: Product
) -> None:
    supplier_id = create_supplier(staff_client)
    response = staff_client.post(
        f"/api/suppliers/{supplier_id}/purchases",
        {
            "invoiceReference": "INV-2026-001",
            "items": [
                {"productId": str(stock_product.pk), "quantity": "2.5000", "unitCost": "4.00"}
            ],
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["purchase"]["totalAmount"] == "10.00"
    assert response.data["supplier"]["totalPurchased"] == "10.00"
    assert response.data["supplier"]["totalPaid"] == "0.00"
    assert response.data["supplier"]["outstandingBalance"] == "10.00"
    assert InventoryStock.objects.get(product=stock_product).quantity == 3.125
    assert SupplierPurchase.objects.count() == 1
    assert SupplierPurchaseLine.objects.count() == 1
    adjustment = InventoryAdjustment.objects.get(product=stock_product)
    assert adjustment.quantity == 2.5
    assert adjustment.reason == "Supplier invoice INV-2026-001"
    suppliers = staff_client.get("/api/suppliers")
    assert suppliers.status_code == 200
    assert suppliers.data["items"][0]["outstandingBalance"] == "10.00"


def test_supplier_payment_cannot_exceed_payable_and_history_is_auditable(
    staff_client: APIClient, stock_product: Product
) -> None:
    supplier_id = create_supplier(staff_client)
    staff_client.post(
        f"/api/suppliers/{supplier_id}/purchases",
        {
            "invoiceReference": "INV-2026-002",
            "items": [
                {"productId": str(stock_product.pk), "quantity": "2.0000", "unitCost": "8.00"}
            ],
        },
        format="json",
    )

    rejected = staff_client.post(
        f"/api/suppliers/{supplier_id}/payments",
        {"amount": "16.01", "method": "cash", "reference": "OVERPAY"},
        format="json",
    )
    assert rejected.status_code == 409
    assert SupplierPayment.objects.count() == 0

    paid = staff_client.post(
        f"/api/suppliers/{supplier_id}/payments",
        {"amount": "6.00", "method": "cash", "reference": "CASH-REF-01"},
        format="json",
    )
    assert paid.status_code == 201
    assert paid.data["supplier"]["totalPurchased"] == "16.00"
    assert paid.data["supplier"]["totalPaid"] == "6.00"
    assert paid.data["supplier"]["outstandingBalance"] == "10.00"

    ledger = staff_client.get(f"/api/suppliers/{supplier_id}/ledger")
    assert ledger.status_code == 200
    assert [entry["type"] for entry in ledger.data["entries"]] == ["payment", "purchase"]
    assert [entry["amount"] for entry in ledger.data["entries"]] == ["-6.00", "16.00"]


def test_duplicate_invoice_is_rejected_without_changing_stock(
    staff_client: APIClient, stock_product: Product
) -> None:
    supplier_id = create_supplier(staff_client)
    payload = {
        "invoiceReference": "DUP-1",
        "items": [{"productId": str(stock_product.pk), "quantity": "1.0000", "unitCost": "5.00"}],
    }
    assert (
        staff_client.post(
            f"/api/suppliers/{supplier_id}/purchases", payload, format="json"
        ).status_code
        == 201
    )

    duplicate = staff_client.post(f"/api/suppliers/{supplier_id}/purchases", payload, format="json")

    assert duplicate.status_code == 409
    assert InventoryStock.objects.get(product=stock_product).quantity == 1.625
    assert SupplierPurchase.objects.count() == 1


def test_supplier_operations_require_staff_authentication() -> None:
    response = APIClient().get("/api/suppliers")

    assert response.status_code == 401

    customer = ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="a-strong-test-password",
        name="Retail Customer",
        roles=["customer"],
    )
    client = APIClient()
    client.force_authenticate(customer)

    assert client.get("/api/suppliers").status_code == 403


@pytest.mark.parametrize("method", ["bank", "jazzcash"])
def test_unverified_supplier_payments_leave_payable_unchanged(staff_client, method):
    supplier_id = create_supplier(staff_client)
    response = staff_client.post(
        f"/api/suppliers/{supplier_id}/payments",
        {"amount": "1.00", "method": method, "reference": "UNVERIFIED"},
        format="json",
    )
    assert response.status_code == 503
    assert SupplierPayment.objects.count() == 0


def test_supplier_payment_reference_is_generated_and_cannot_be_reused(staff_client):
    from apps.suppliers.models import Supplier

    supplier_id = create_supplier(staff_client)
    supplier = Supplier.objects.get(pk=supplier_id)
    SupplierPurchase.objects.create(
        supplier=supplier,
        invoice_reference="REF-TEST",
        total_amount="10.00",
        received_by=staff_client.handler._force_user,
    )
    url = f"/api/suppliers/{supplier_id}/payments"
    generated = staff_client.post(url, {"amount": "1.00", "method": "cash"}, format="json")
    assert generated.status_code == 201
    assert generated.data["payment"]["reference"].startswith("PAYMENT")
    payload = {"amount": "1.00", "method": "cash", "reference": "CASH-001"}
    assert staff_client.post(url, payload, format="json").status_code == 201
    assert staff_client.post(url, payload, format="json").status_code == 409
    assert SupplierPayment.objects.count() == 2
    assert staff_client.get("/api/suppliers").data["items"][0]["outstandingBalance"] == "8.00"


def test_packaged_delivery_rejects_fraction_without_stock_or_payable_changes(
    staff_client, stock_product
):
    supplier_id = create_supplier(staff_client)
    stock_product.unit = "pack"
    stock_product.save(update_fields=["unit"])
    response = staff_client.post(
        f"/api/suppliers/{supplier_id}/purchases",
        {
            "invoiceReference": "FRACTION",
            "items": [{"productId": str(stock_product.pk), "quantity": "0.5", "unitCost": "10.00"}],
        },
        format="json",
    )
    assert response.status_code == 422
    assert SupplierPurchase.objects.count() == 0
    assert InventoryStock.objects.get(product=stock_product).quantity == 0.625


@pytest.mark.parametrize("role", ["cashier", "inventory", "customer", "procurement", "accountant"])
def test_supplier_role_boundaries(staff_client, role):
    supplier_id = create_supplier(staff_client)
    user = staff_client.handler._force_user
    user.is_superuser = False
    user.roles = [role]
    user.save(update_fields=["is_superuser", "roles"])
    can_read = role in {"procurement", "accountant"}
    assert staff_client.get("/api/suppliers").status_code == (200 if can_read else 403)
    assert staff_client.get(f"/api/suppliers/{supplier_id}/ledger").status_code == (
        200 if can_read else 403
    )
    create = staff_client.post("/api/suppliers", {"name": "Role test"}, format="json")
    assert create.status_code == (201 if role == "procurement" else 403)
    # Malformed payloads must only reach validation for authorized roles.
    purchase = staff_client.post(f"/api/suppliers/{supplier_id}/purchases", {}, format="json")
    payment = staff_client.post(f"/api/suppliers/{supplier_id}/payments", {}, format="json")
    assert purchase.status_code == (422 if role == "procurement" else 403)
    assert payment.status_code == (422 if role == "accountant" else 403)


@pytest.mark.parametrize("phone", ["not-a-phone", "03001234567", "+123"])
def test_supplier_invalid_phone_is_rejected(staff_client, phone):
    response = staff_client.post(
        "/api/suppliers", {"name": "Supplier", "phone": phone}, format="json"
    )
    assert response.status_code == 422


def test_supplier_cash_payment_generates_reference(staff_client, stock_product):
    supplier_id = create_supplier(staff_client)
    purchase = staff_client.post(
        f"/api/suppliers/{supplier_id}/purchases",
        {
            "invoiceReference": "EXTERNAL-INV",
            "items": [{"productId": str(stock_product.pk), "quantity": "2", "unitCost": "10"}],
        },
        format="json",
    )
    assert purchase.status_code == 201
    refs = []
    for _ in range(2):
        response = staff_client.post(
            f"/api/suppliers/{supplier_id}/payments",
            {"amount": "5", "method": "cash"},
            format="json",
        )
        assert response.status_code == 201
        refs.append(response.data["payment"]["reference"])
    assert len(set(refs)) == 2
    assert all(ref.startswith("PAYMENT") for ref in refs)
    assert SupplierPayment.objects.count() == 2
