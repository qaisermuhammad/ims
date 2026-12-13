from decimal import Decimal

import pytest

from apps.contracts.errors import ApiError
from apps.credit.models import CreditAccount
from apps.credit.services import record_payment
from apps.customers.models import Customer
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("method", ["bank_transfer", "jazzcash", "card"])
def test_unverified_credit_payment_does_not_change_balance(method):
    customer = Customer.objects.create(name="Buyer", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    with pytest.raises(ApiError) as error:
        record_payment(account.pk, {"amount": Decimal("10"), "method": method, "reference": "REF"})
    assert error.value.http_status == 503
    account.refresh_from_db()
    assert account.balance == 100
    assert not Payment.objects.exists()


def test_duplicate_cash_receipt_is_rejected_before_balance_change():
    customer = Customer.objects.create(name="Buyer", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    Payment.objects.create(account=account, amount="10", method="cash", reference="RECEIPT-1")
    with pytest.raises(ApiError) as error:
        record_payment(
            account.pk, {"amount": Decimal("10"), "method": "cash", "reference": "RECEIPT-1"}
        )
    assert error.value.http_status == 409
    account.refresh_from_db()
    assert account.balance == 100
    assert Payment.objects.count() == 1


def test_customer_statement_and_partial_payment_reconcile():
    import uuid

    from apps.credit.ledger import post_balanced_pair
    from apps.credit.services import account_statement

    customer = Customer.objects.create(name="Statement Buyer", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    invoice = uuid.uuid4()
    post_balanced_pair(account, Decimal("100"), "debit", "sale", invoice, invoice, None)
    record_payment(
        account.pk, {"amount": Decimal("25.50"), "method": "cash", "reference": "PART-1"}
    )
    statement = account_statement(account.pk)
    assert statement["reconciled"] is True
    assert statement["totalDebits"] == "100.00"
    assert statement["totalCredits"] == "25.50"
    assert statement["ledgerBalance"] == "74.50"
    assert [row["balance"] for row in statement["entries"]] == ["74.50", "100.00"]
    assert statement["entries"][0]["reference"] == "PART-1"
    assert not statement["hasMore"]
    record_payment(account.pk, {"amount": Decimal("74.50"), "method": "cash", "reference": "FINAL"})
    assert account_statement(account.pk)["ledgerBalance"] == "0.00"


def test_inconsistent_account_is_blocked_even_if_payment_is_small():
    import uuid

    from apps.credit.ledger import post_balanced_pair
    from apps.credit.services import account_statement

    customer = Customer.objects.create(name="Mismatch", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    invoice = uuid.uuid4()
    post_balanced_pair(account, Decimal("120"), "debit", "sale", invoice, invoice, None)
    assert not account_statement(account.pk)["reconciled"]
    with pytest.raises(ApiError) as error:
        record_payment(account.pk, {"amount": Decimal("10"), "method": "cash", "reference": "BAD"})
    assert error.value.http_status == 409
    assert not Payment.objects.exists()
    account.refresh_from_db()
    assert account.balance == 100


@pytest.mark.parametrize(
    "role,expected", [("accountant", 200), ("cashier", 403), ("customer", 403)]
)
def test_statement_access_is_limited_to_accountants(role, expected):
    import uuid

    from rest_framework.test import APIClient

    from apps.authentication.models import ApplicationUser

    customer = Customer.objects.create(name="Private account", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance=0, credit_limit=200)
    user = ApplicationUser.objects.create_user(
        name="Role user",
        email=f"{uuid.uuid4()}@example.test",
        phone=f"+92301{uuid.uuid4().int % 10**7:07d}",
        password="Strong-pass-2026!",
        roles=[role],
    )
    client = APIClient()
    client.force_authenticate(user)
    assert client.get(f"/api/credit/accounts/{account.pk}/statement").status_code == expected


def test_statement_running_balance_includes_entries_before_display_limit():
    import uuid

    from apps.credit.ledger import post_balanced_pair
    from apps.credit.services import account_statement

    customer = Customer.objects.create(name="Long history", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="101", credit_limit="200")
    for _ in range(101):
        invoice = uuid.uuid4()
        post_balanced_pair(account, Decimal("1"), "debit", "sale", invoice, invoice, None)
    statement = account_statement(account.pk)
    assert statement["totalDebits"] == "101.00"
    assert statement["reconciled"] is True
    assert statement["hasMore"] is True
    assert len(statement["entries"]) == 100
    assert statement["entries"][0]["balance"] == "101.00"
    assert statement["entries"][-1]["balance"] == "2.00"


def test_credit_receipt_remembers_the_recording_accountant():
    import uuid

    from rest_framework.test import APIClient

    from apps.authentication.models import ApplicationUser
    from apps.credit.ledger import post_balanced_pair

    customer = Customer.objects.create(name="Audit buyer", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    invoice = uuid.uuid4()
    post_balanced_pair(account, Decimal("100"), "debit", "sale", invoice, invoice, None)
    user = ApplicationUser.objects.create_user(
        name="Receipt accountant",
        email="recorder@example.test",
        phone="+923011234567",
        password="Strong-pass-2026!",
        roles=["accountant"],
    )
    client = APIClient()
    client.force_authenticate(user)
    response = client.post(
        f"/api/credit/accounts/{account.pk}/payments",
        {"amount": "10.00", "method": "cash", "reference": "TRACEABLE"},
        format="json",
    )
    assert response.status_code == 201
    assert Payment.objects.get(reference="TRACEABLE").recorded_by == user
    assert client.get("/api/credit/payments").data["items"][0]["recordedBy"] == "Receipt accountant"


def test_cash_payment_generates_receipt_when_reference_is_omitted():
    import uuid

    from apps.credit.ledger import post_balanced_pair
    from apps.credit.services import account_statement

    customer = Customer.objects.create(name="Auto receipt", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    invoice = uuid.uuid4()
    post_balanced_pair(account, Decimal("100"), "debit", "sale", invoice, invoice, None)
    for _ in range(2):
        record_payment(account.pk, {"amount": Decimal("10"), "method": "cash"})
    receipts = list(Payment.objects.values_list("reference", flat=True))
    assert len(set(receipts)) == 2
    assert all(ref.startswith("RECEIPT") for ref in receipts)
    assert account_statement(account.pk)["ledgerBalance"] == "80.00"


def test_statement_displays_automatically_assigned_pos_receipt():
    from apps.credit.ledger import post_balanced_pair
    from apps.credit.services import account_statement
    from apps.orders.models import Sale

    customer = Customer.objects.create(name="Receipt buyer", phone="+923001234567")
    account = CreditAccount.objects.create(customer=customer, balance="100", credit_limit="200")
    sale = Sale.objects.create(
        customer=customer,
        receipt_number="POS-AUTOMATIC-123",
        total="100",
        payment_method="credit",
        payment_status="unpaid",
    )
    post_balanced_pair(account, Decimal("100"), "debit", "sale", sale.pk, sale.pk, None)
    assert account_statement(account.pk)["entries"][0]["reference"] == sale.receipt_number
