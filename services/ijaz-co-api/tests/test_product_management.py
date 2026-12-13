from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.catalog.models import Product
from apps.customers.models import Customer
from apps.inventory.models import InventoryAdjustment, InventoryStock
from apps.orders.models import Sale

pytestmark = pytest.mark.django_db


@pytest.fixture
def manager():
    user = ApplicationUser.objects.create_user(
        email="inventory@example.test",
        phone="0300 1234567",
        password="Strong-password!",
        name="Inventory",
        roles=["inventory"],
    )
    client = APIClient()
    client.force_authenticate(user)
    return client


def create_product(client, **changes):
    response = client.post(
        "/api/products",
        {
            "name": "Basmati Rice",
            "sku": "RICE-1",
            "unit": "kg",
            "description": "Long-grain rice",
            "imageUrl": "https://example.com/rice.jpg",
            "retailPrice": "400.00",
            "wholesalePrice": "380.00",
            "initialQuantity": "5.0000",
            "reorderPoint": "1.0000",
            **changes,
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    return response.data["product"]["productId"]


def test_inventory_can_create_edit_and_delete_without_losing_history(manager):
    product_id = create_product(manager)
    response = manager.patch(
        f"/api/products/{product_id}",
        {
            "name": "Premium Basmati",
            "description": "Updated description",
            "imageUrl": "",
            "quantity": "3.5000",
            "expectedQuantity": "5.0000",
            "reason": "Stock count",
            "retailPrice": "450.00",
        },
        format="json",
    )
    assert response.status_code == 200, response.data
    assert response.data["product"]["quantity"] == "3.5000"
    assert response.data["product"]["description"] == "Updated description"
    assert InventoryAdjustment.objects.filter(
        reason="Stock count", quantity=Decimal("-1.5")
    ).exists()
    assert manager.delete(f"/api/products/{product_id}").status_code == 200
    assert Product.objects.filter(pk=product_id, is_active=False).exists()
    assert InventoryStock.objects.filter(pk=product_id).exists()
    assert manager.get(f"/api/products/{product_id}").status_code == 404
    assert manager.get("/api/products").data["items"] == []


def test_stale_or_negative_stock_update_is_rejected(manager):
    product_id = create_product(manager)
    for payload, code in [
        ({"quantity": "2", "expectedQuantity": "6", "reason": "Count"}, 409),
        ({"quantity": "-1", "expectedQuantity": "5", "reason": "Count"}, 422),
        ({"quantity": "2", "expectedQuantity": "5"}, 422),
    ]:
        response = manager.patch(f"/api/products/{product_id}", payload, format="json")
        assert response.status_code == code, response.data
    assert InventoryStock.objects.get(pk=product_id).quantity == 5


@pytest.mark.parametrize("role", ["customer", "cashier", "procurement", "accountant"])
def test_product_mutations_require_inventory_or_owner(manager, role):
    product_id = create_product(manager)
    user = ApplicationUser.objects.create_user(
        email="other@example.test",
        phone="0301 1234567",
        password="Strong-password!",
        name="Other",
        roles=[role],
    )
    manager.force_authenticate(user)
    assert (
        manager.patch(f"/api/products/{product_id}", {"name": "Changed"}, format="json").status_code
        == 403
    )
    assert manager.delete(f"/api/products/{product_id}").status_code == 403


def test_orders_and_pos_reject_aggregate_overselling_and_allow_exact_stock(manager):
    product_id = create_product(manager)
    user = ApplicationUser.objects.create_user(
        email="cashier@example.test",
        phone="0301 1234567",
        password="Strong-password!",
        name="Cashier",
        roles=["cashier"],
    )
    customer = Customer.objects.create(name="Buyer", phone="0302 1234567")
    manager.force_authenticate(user)
    duplicate_items = [{"productId": product_id, "quantity": "3"}] * 2
    response = manager.post(
        "/api/orders",
        {
            "customerId": str(customer.pk),
            "items": duplicate_items,
            "paymentMethod": "cash",
        },
        format="json",
    )
    assert response.status_code == 409, response.data
    response = manager.post(
        "/api/pos/sales",
        {
            "items": duplicate_items,
            "payment": {"method": "cash"},
        },
        format="json",
    )
    assert response.status_code == 409, response.data
    assert InventoryStock.objects.get(pk=product_id).quantity == 5
    assert not Sale.objects.exists()
    response = manager.post(
        "/api/pos/sales",
        {
            "items": [{"productId": product_id, "quantity": "5"}],
            "payment": {"method": "cash"},
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    assert InventoryStock.objects.get(pk=product_id).quantity == 0


def test_packaged_product_cannot_have_fractional_stock(manager):
    product_id = create_product(manager, unit="bottle")
    response = manager.patch(
        f"/api/products/{product_id}",
        {
            "quantity": "2.5",
            "expectedQuantity": "5",
            "reason": "Count",
        },
        format="json",
    )
    assert response.status_code == 422
    assert InventoryStock.objects.get(pk=product_id).quantity == 5

@pytest.mark.parametrize('url', ['http://example.com/photo.jpg', 'ftp://example.com/photo.jpg'])
def test_product_photo_requires_https(manager, url):
    product_id = create_product(manager)
    response = manager.patch(
        f'/api/products/{product_id}', {'imageUrl': url}, format='json'
    )
    assert response.status_code == 422
    assert Product.objects.get(pk=product_id).image_url == 'https://example.com/rice.jpg'
