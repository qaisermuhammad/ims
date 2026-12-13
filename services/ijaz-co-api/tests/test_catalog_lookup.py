import uuid

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.catalog.models import Product
from apps.inventory.models import InventoryStock

pytestmark = pytest.mark.django_db


def create_product(*, sku: str, barcode: str | None) -> Product:
    product = Product.objects.create(
        name="Basmati Rice",
        sku=sku,
        barcode=barcode,
        unit="kg",
        retail_price="440.00",
        wholesale_price="420.00",
    )
    InventoryStock.objects.create(product=product, quantity="184.3750", reorder_point="30.0000")
    return product


def staff_client() -> APIClient:
    staff = ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="a-strong-test-password",
        name="Counter Staff",
        roles=["staff"],
        is_staff=True,
    )
    client = APIClient()
    client.force_authenticate(staff)
    return client


def test_staff_can_lookup_product_by_exact_sku_or_barcode() -> None:
    product = create_product(sku="RICE-001", barcode="8901234567890")
    client = staff_client()

    for code in ("RICE-001", "8901234567890"):
        response = client.get("/api/products/lookup", {"code": code})
        assert response.status_code == 200
        assert response.data["product"] == {
        "description": "",
        "imageUrl": "",
        "quantity": "184.3750",
            "productId": str(product.pk),
            "name": "Basmati Rice",
            "sku": "RICE-001",
            "barcode": "8901234567890",
            "unit": "kg",
            "prices": {"retail": "440.00", "wholesale": "420.00"},
            "stockStatus": "in_stock",
        }


def test_code_lookup_is_exact_and_reports_unknown_codes() -> None:
    create_product(sku="RICE-001", barcode="8901234567890")

    response = staff_client().get("/api/products/lookup", {"code": "RICE"})

    assert response.status_code == 404
    assert response.data["error"]["code"] == "NOT_FOUND"


def test_code_lookup_rejects_an_ambiguous_cross_field_match() -> None:
    create_product(sku="RICE-001", barcode="SHARED-CODE")
    create_product(sku="SHARED-CODE", barcode=None)

    response = staff_client().get("/api/products/lookup", {"code": "SHARED-CODE"})

    assert response.status_code == 409
    assert response.data["error"]["code"] == "CONFLICT"


def test_product_code_lookup_requires_staff_authentication() -> None:
    response = APIClient().get("/api/products/lookup", {"code": "RICE-001"})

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

    assert client.get("/api/products/lookup", {"code": "RICE-001"}).status_code == 403
