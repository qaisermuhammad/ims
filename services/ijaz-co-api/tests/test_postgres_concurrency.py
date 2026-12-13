from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection
from django.utils import timezone

from apps.catalog.models import Product
from apps.contracts.errors import ApiError
from apps.credit.services import process_sync_operation
from apps.inventory.models import InventoryStock
from apps.orders.models import Sale
from apps.orders.services import create_pos_sale
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def scarce_stock():
    if connection.vendor != "postgresql":
        pytest.skip("Row-lock concurrency requires the disposable PostgreSQL runner")
    user = get_user_model().objects.create_user(
        email="concurrency@example.test", phone="+923001234567", name="Counter",
        password="Isolated-test-only-938!", roles=["cashier"],
    )
    product = Product.objects.create(
        name="Last pack", sku="LAST", unit="pack", retail_price="10", wholesale_price="10"
    )
    InventoryStock.objects.create(product=product, quantity="1", reorder_point="1")
    return user.pk, product.pk


def compete(user_id, operation):
    barrier = Barrier(2)

    def run(_):
        close_old_connections()
        try:
            user = get_user_model().objects.get(pk=user_id)
            barrier.wait(timeout=10)
            return operation(user)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(run, range(2)))


def test_concurrent_sales_cannot_both_sell_the_last_pack(scarce_stock):
    user_id, product_id = scarce_stock
    payload = {"items": [{"productId": product_id, "quantity": Decimal("1")}],
               "payment": {"method": "cash", "cashReceived": Decimal("10")},
               "expectedTotal": Decimal("10")}

    def sell(user):
        try:
            create_pos_sale(payload, user)
            return "accepted"
        except ApiError:
            return "rejected"

    assert sorted(compete(user_id, sell)) == ["accepted", "rejected"]
    assert InventoryStock.objects.get(product_id=product_id).quantity == 0
    assert Sale.objects.count() == Payment.objects.count() == 1


def test_concurrent_retries_share_one_receipt_and_one_stock_deduction(scarce_stock):
    user_id, product_id = scarce_stock
    operation = {"idempotencyKey": uuid4(), "type": "pos-sale",
                 "occurredAt": timezone.now(), "payload": {
                     "items": [{"productId": str(product_id), "quantity": "1"}],
                     "payment": {"method": "cash", "cashReceived": "10.00"},
                     "expectedTotal": "10.00"}}
    results = compete(user_id, lambda user: process_sync_operation("concurrent", operation, user))
    assert results[0] == results[1]
    assert results[0]["status"] == "accepted"
    assert InventoryStock.objects.get(product_id=product_id).quantity == 0
    assert Sale.objects.count() == Payment.objects.count() == 1
