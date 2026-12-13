import uuid
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.catalog.models import Product
from apps.credit.models import CreditAccount, StoredCreditEntry
from apps.customers.models import Customer
from apps.inventory.models import InventoryStock
from apps.orders.models import Sale
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db


@pytest.fixture
def counter():
    user = ApplicationUser.objects.create_user(
        email="cashier@example.test",
        phone="03001234567",
        name="Cashier",
        password="Strong-password!",
        roles=["cashier"],
    )
    product = Product.objects.create(
        name="Rice",
        sku="RICE",
        unit="kg",
        retail_price="1.00",
        wholesale_price="0.80",
    )
    InventoryStock.objects.create(product=product, quantity="10", reorder_point="1")
    client = APIClient()
    client.force_authenticate(user)
    return client, product


def sale_payload(product, **changes):
    return {
        "items": [{"productId": str(product.pk), "quantity": "1.2550"}],
        "payment": {"method": "cash", "cashReceived": "2.00"},
        "expectedTotal": "1.26",
        **changes,
    }


def test_registered_customer_search_exposes_signed_credit_and_rejects_over_limit(counter):
    client, product = counter
    customer = Customer.objects.create(
        name="Amina Noor", phone="03009998877", email="amina@example.test"
    )
    account = CreditAccount.objects.create(customer=customer, balance="12.00", credit_limit="10.00")
    for query in ("Amina", "998877", "amina@example.test"):
        response = client.get("/api/customers", {"q": query})
        assert response.status_code == 200, response.data
        row = response.data["items"][0]
        assert row["customerId"] == str(customer.pk)
        assert row["credit"] == {
            "outstanding": "12.00",
            "limit": "10.00",
            "available": "-2.00",
            "status": "current",
            "dueDate": None,
            "storedBalance": "0.00",
            "netBalance": "-12.00",
        }
    response = client.post(
        "/api/pos/sales",
        sale_payload(product, customerId=str(customer.pk), payment={"method": "credit"}),
        format="json",
    )
    assert response.status_code == 409, response.data
    assert not Sale.objects.exists()
    account.refresh_from_db()
    assert account.balance == Decimal("12.00")


def test_cash_receipt_uses_server_rounding_and_net_payment(counter):
    client, product = counter
    response = client.post("/api/pos/sales", sale_payload(product), format="json")
    assert response.status_code == 201, response.data
    receipt = response.data["receipt"]
    assert receipt["total"] == "1.26"
    assert receipt["cashReceived"] == "2.00"
    assert receipt["change"] == "0.74"
    assert receipt["items"][0]["name"] == "Rice"
    assert receipt["items"][0]["quantity"] == "1.2550"
    assert Payment.objects.get().amount == Decimal("1.26")
    assert InventoryStock.objects.get(product=product).quantity == Decimal("8.745")


@pytest.mark.parametrize(
    "changes,status",
    [
        ({"expectedTotal": "1.25"}, 409),
        ({"payment": {"method": "cash", "cashReceived": "1.25"}}, 422),
        ({"payment": {"method": "bank_transfer"}}, 422),
        ({"payment": {"method": "credit"}}, 422),
        ({"payment": {"method": "bank_transfer", "reference": "BANK-1", "cashReceived": "2"}}, 422),
    ],
)
def test_invalid_checkout_rolls_back_inventory_and_payment(counter, changes, status):
    client, product = counter
    response = client.post("/api/pos/sales", sale_payload(product, **changes), format="json")
    assert response.status_code == status, response.data
    assert InventoryStock.objects.get(product=product).quantity == 10
    assert not Sale.objects.exists()
    assert not Payment.objects.exists()


def test_bank_transfer_records_reference(counter):
    client, product = counter
    response = client.post(
        "/api/pos/sales",
        sale_payload(product, payment={"method": "bank_transfer", "reference": "BANK-123"}),
        format="json",
    )
    assert response.status_code == 503, response.data
    assert not Payment.objects.exists()
    assert not Sale.objects.exists()
    assert InventoryStock.objects.get(product=product).quantity == 10


def test_blocked_credit_account_cannot_allocate_stock(counter):
    client, product = counter
    customer = Customer.objects.create(name="Buyer", phone="+923011234567")
    CreditAccount.objects.create(
        customer=customer, credit_limit="100", balance="0", status="blocked"
    )
    response = client.post(
        "/api/pos/sales",
        sale_payload(product, customerId=str(customer.pk), payment={"method": "credit"}),
        format="json",
    )
    assert response.status_code == 403, response.data
    assert InventoryStock.objects.get(product=product).quantity == 10
    assert not Sale.objects.exists()


@pytest.mark.parametrize("limit,remaining", [("2.00", "0.74"), ("1.26", "0.00")])
def test_credit_receipt_preserves_remaining_limit_at_sale_time(counter, limit, remaining):
    client, product = counter
    customer = Customer.objects.create(name="Credit Buyer", phone="03005554433")
    CreditAccount.objects.create(customer=customer, credit_limit=limit)
    response = client.post(
        "/api/pos/sales",
        sale_payload(product, customerId=str(customer.pk), payment={"method": "credit"}),
        format="json",
    )
    assert response.status_code == 201, response.data
    assert response.data["receipt"]["creditAvailableAfter"] == remaining
    recent = client.get("/api/pos/sales/recent")
    assert recent.data["items"][0]["creditAvailableAfter"] == remaining


def test_partial_cash_sale_posts_only_unpaid_amount_to_udhaar(counter):
    client, product = counter
    customer = Customer.objects.create(name="Partial Buyer", phone="03005550001")
    account = CreditAccount.objects.create(customer=customer, credit_limit="10.00")
    response = client.post(
        "/api/pos/sales",
        sale_payload(
            product,
            customerId=str(customer.pk),
            payment={"method": "cash", "amount": "0.60", "cashReceived": "0.60"},
        ),
        format="json",
    )
    assert response.status_code == 201, response.data
    receipt = response.data["receipt"]
    assert (receipt["paidAmount"], receipt["udhaarAdded"], receipt["paymentStatus"]) == (
        "0.60",
        "0.66",
        "due",
    )
    account.refresh_from_db()
    assert account.balance == Decimal("0.66")
    assert Payment.objects.get(sale_id=response.data["sale"]["saleId"]).amount == Decimal("0.60")


def test_excess_cash_is_held_for_registered_customer_without_change(counter):
    client, product = counter
    customer = Customer.objects.create(name="Prepaid Buyer", phone="03005550002")
    account = CreditAccount.objects.create(customer=customer, credit_limit="10.00")
    response = client.post(
        "/api/pos/sales",
        sale_payload(
            product,
            customerId=str(customer.pk),
            payment={"method": "cash", "cashReceived": "2.00", "storeExcess": True},
        ),
        format="json",
    )
    assert response.status_code == 201, response.data
    receipt = response.data["receipt"]
    assert (receipt["storedCreditAdded"], receipt["storedCreditBalance"], receipt["change"]) == (
        "0.74",
        "0.74",
        "0.00",
    )
    assert StoredCreditEntry.objects.get(account=account).amount == Decimal("0.74")
    assert Payment.objects.get(sale_id=response.data["sale"]["saleId"]).amount == Decimal("1.26")
    assert (
        client.get("/api/customers", {"q": "Prepaid Buyer"}).data["items"][0]["credit"][
            "storedBalance"
        ]
        == "0.74"
    )


def test_partial_and_excess_cash_require_registered_customer(counter):
    client, product = counter
    for payment in (
        {"method": "cash", "amount": "0.60", "cashReceived": "0.60"},
        {"method": "cash", "cashReceived": "2.00", "storeExcess": True},
    ):
        response = client.post(
            "/api/pos/sales", sale_payload(product, payment=payment), format="json"
        )
        assert response.status_code == 422, response.data
    assert not Sale.objects.exists()
    assert not Payment.objects.exists()


@pytest.mark.security
def test_customer_search_injection_is_literal_and_cannot_change_balances(counter):
    client, _ = counter
    customer = Customer.objects.create(name="Safe Buyer", phone="03005550004")
    account = CreditAccount.objects.create(customer=customer, credit_limit="100.00")
    response = client.get("/api/customers", {"q": "%' OR 1=1; DROP TABLE credit_accounts; --"})
    assert response.status_code == 200, response.data
    assert response.data["items"] == []
    account.refresh_from_db()
    assert account.balance == Decimal("0.00")
    assert Customer.objects.filter(pk=customer.pk).exists()


def test_one_thousand_rupee_partial_and_overpayment_accounting(counter):
    client, product = counter
    product.retail_price = Decimal("1000.00")
    product.save(update_fields=["retail_price"])
    customer = Customer.objects.create(name="Example Buyer", phone="03005550003")
    account = CreditAccount.objects.create(customer=customer, credit_limit="1000.00")
    item = [{"productId": str(product.pk), "quantity": "1"}]
    partial = client.post(
        "/api/pos/sales",
        {
            "customerId": str(customer.pk),
            "items": item,
            "expectedTotal": "1000.00",
            "payment": {"method": "cash", "amount": "600.00", "cashReceived": "600.00"},
        },
        format="json",
    )
    assert partial.status_code == 201, partial.data
    assert partial.data["receipt"]["udhaarAdded"] == "400.00"
    overpaid = client.post(
        "/api/pos/sales",
        {
            "customerId": str(customer.pk),
            "items": item,
            "expectedTotal": "1000.00",
            "payment": {"method": "cash", "cashReceived": "2000.00", "storeExcess": True},
        },
        format="json",
    )
    assert overpaid.status_code == 201, overpaid.data
    assert overpaid.data["receipt"]["storedCreditAdded"] == "1000.00"
    account.refresh_from_db()
    assert account.balance == Decimal("400.00")
    assert StoredCreditEntry.objects.get(account=account).amount == Decimal("1000.00")
    summary = client.get("/api/customers", {"q": "Example Buyer"}).data["items"][0]["credit"]
    assert (summary["storedBalance"], summary["outstanding"], summary["netBalance"]) == (
        "1000.00",
        "400.00",
        "600.00",
    )


def test_sync_retries_return_the_original_receipt_without_duplicate_stock_or_payment(counter):
    client, product = counter
    operation = {
        "idempotencyKey": str(uuid.uuid4()),
        "type": "pos-sale",
        "payload": sale_payload(product),
        "occurredAt": timezone.now().isoformat(),
    }
    payload = {"clientId": "test-counter", "operations": [operation]}
    first = client.post("/api/sync/operations", payload, format="json")
    assert first.status_code == 200, first.data
    product.name = "New name"
    product.retail_price = "3"
    product.save()
    second = client.post("/api/sync/operations", payload, format="json")
    assert first.data == second.data
    assert first.data["results"][0]["receipt"]["items"][0]["name"] == "Rice"
    assert Sale.objects.count() == Payment.objects.count() == 1
    assert InventoryStock.objects.get(product=product).quantity == Decimal("8.745")


def test_sync_rejection_returns_actionable_reason(counter):
    client, product = counter
    operation = {
        "idempotencyKey": str(uuid.uuid4()),
        "type": "pos-sale",
        "payload": sale_payload(product, expectedTotal="999.00"),
        "occurredAt": timezone.now().isoformat(),
    }
    response = client.post(
        "/api/sync/operations",
        {"clientId": "test-counter", "operations": [operation]},
        format="json",
    )
    assert response.status_code == 207, response.data
    assert response.data["results"][0]["status"] == "rejected"
    assert "Prices have changed" in response.data["results"][0]["message"]
    assert InventoryStock.objects.get(product=product).quantity == 10


@pytest.mark.parametrize("method", ["card", "easypaisa", "jazzcash", "raast", "bank_transfer"])
def test_unconfigured_electronic_methods_never_record_payment_or_allocate_stock(counter, method):
    client, product = counter
    response = client.post(
        "/api/pos/sales",
        sale_payload(product, payment={"method": method, "reference": "UNVERIFIED"}),
        format="json",
    )
    assert response.status_code == 503, response.data
    assert not Payment.objects.exists()
    assert not Sale.objects.exists()
    assert InventoryStock.objects.get(product=product).quantity == 10


def test_cash_receipt_and_tender_survive_product_changes(counter):
    client, product = counter
    response = client.post("/api/pos/sales", sale_payload(product), format="json")
    assert response.status_code == 201
    receipt = response.data["receipt"]
    payment = Payment.objects.get()
    assert payment.cash_received == Decimal("2.00")
    assert payment.change_given == Decimal("0.74")
    product.name = "Changed name"
    product.save()
    assert Sale.objects.get().receipt_snapshot == receipt
    recent = client.get("/api/pos/sales/recent")
    assert recent.data["items"][0]["receipt"] == receipt


def test_daily_sales_attribute_each_sale_to_authenticated_cashier(counter):
    first_client, product = counter
    second = ApplicationUser.objects.create_user(
        email="second-cashier@example.test",
        phone="03007654321",
        name="Second Cashier",
        password="Strong-password!",
        roles=["cashier"],
    )
    second_client = APIClient()
    second_client.force_authenticate(second)
    first = first_client.post("/api/pos/sales", sale_payload(product), format="json")
    second_sale = second_client.post("/api/pos/sales", sale_payload(product), format="json")
    assert first.status_code == second_sale.status_code == 201
    assert first.data["receipt"]["cashierName"] == "Cashier"
    assert second_sale.data["receipt"]["cashierId"] == str(second.pk)
    rows = first_client.get("/api/pos/sales/recent").data["items"]
    assert {row["cashierName"] for row in rows} == {"Cashier", "Second Cashier"}
    assert {row["cashierId"] for row in rows} == {
        str(first.data["receipt"]["cashierId"]),
        str(second.pk),
    }
    assert (
        Sale.objects.get(receipt_number=first.data["receipt"]["receiptNumber"]).created_by.name
        == "Cashier"
    )
    assert (
        Sale.objects.get(receipt_number=second_sale.data["receipt"]["receiptNumber"]).created_by_id
        == second.pk
    )


def test_daily_sales_are_complete_and_receipts_archive_by_year_month(
    counter, tmp_path, settings, django_capture_on_commit_callbacks
):
    import json
    from calendar import month_name
    from zoneinfo import ZoneInfo

    settings.RECEIPT_ARCHIVE_ROOT = tmp_path
    client, product = counter
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(22):
            result = client.post("/api/pos/sales", sale_payload(product), format="json")
            assert result.status_code == 201
            InventoryStock.objects.filter(product=product).update(quantity=10)
    today = timezone.localtime(timezone.now(), ZoneInfo(settings.DOCUMENT_NUMBER_TIME_ZONE)).date()
    response = client.get("/api/pos/sales/recent", {"date": today.isoformat()})
    assert response.status_code == 200
    assert len(response.data["items"]) == 22
    other_day = client.get("/api/pos/sales/recent", {"date": "2000-01-01"})
    assert other_day.status_code == 200
    assert other_day.data["items"] == []
    assert client.get("/api/pos/sales/recent", {"date": "not-a-date"}).status_code == 400
    assert len(list((tmp_path / str(today.year)).iterdir())) == 12
    month = tmp_path / str(today.year) / month_name[today.month]
    archived = list(month.glob("*.json"))
    assert len(archived) == 22
    assert all(json.loads(path.read_text(encoding="utf-8"))["receiptNumber"] for path in archived)


def test_cookie_session_checkout_retries_are_idempotent(counter):
    """Exercise the real lazy session user rather than force_authenticate's model."""
    from django.core.cache import cache

    cache.clear()
    _, product = counter
    client = APIClient(enforce_csrf_checks=True)
    csrf = client.get("/api/auth/csrf").data["csrfToken"]
    logged_in = client.post(
        "/api/auth/login",
        {"email": "cashier@example.test", "password": "Strong-password!"},
        format="json",
        HTTP_X_SESSION_MODE="cookie",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert logged_in.status_code == 200
    key = str(uuid.uuid4())
    payload = {
        "clientId": "browser-regression",
        "operations": [
            {
                "idempotencyKey": key,
                "type": "pos-sale",
                "occurredAt": timezone.now().isoformat(),
                "payload": sale_payload(product),
            }
        ],
    }
    headers = {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}
    first = client.post("/api/sync/operations", payload, format="json", **headers)
    assert first.status_code == 200, first.data
    second = client.post("/api/sync/operations", payload, format="json", **headers)
    assert second.status_code == 200, second.data
    assert first.data == second.data
    assert Sale.objects.count() == 1
    assert Payment.objects.count() == 1
    assert InventoryStock.objects.get(product=product).quantity == Decimal("8.7450")
