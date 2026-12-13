from apps.credit.serializers import CreditPaymentRequestSerializer
from apps.customers.serializers import CreateCustomerRequestSerializer
from apps.orders.serializers import SyncOperationsRequestSerializer


def test_customer_request_accepts_contract_fields_and_rejects_unknown_fields() -> None:
    serializer = CreateCustomerRequestSerializer(
        data={"name": "Ayesha Khan", "phone": "+923001234567"}
    )
    assert serializer.is_valid(), serializer.errors

    serializer = CreateCustomerRequestSerializer(
        data={"name": "Ayesha Khan", "phone": "+923001234567", "isAdmin": True}
    )
    assert not serializer.is_valid()
    assert "isAdmin" in serializer.errors


def test_credit_payment_requires_positive_currency_amount() -> None:
    valid = CreditPaymentRequestSerializer(data={"amount": "500.00", "method": "cash"})
    assert valid.is_valid(), valid.errors

    invalid = CreditPaymentRequestSerializer(data={"amount": "0.00", "method": "cash"})
    assert not invalid.is_valid()


def test_sync_operations_validate_ids_and_reject_unknown_nested_fields() -> None:
    serializer = SyncOperationsRequestSerializer(
        data={
            "clientId": "pos-terminal-1",
            "operations": [
                {
                    "idempotencyKey": "7ef101e9-6dc4-42c6-b514-cd45b04472c0",
                    "type": "sale",
                    "payload": {"items": []},
                    "occurredAt": "2026-11-05T05:00:00Z",
                }
            ],
        }
    )
    assert serializer.is_valid(), serializer.errors

    serializer = SyncOperationsRequestSerializer(
        data={
            "clientId": "pos-terminal-1",
            "operations": [
                {
                    "idempotencyKey": "7ef101e9-6dc4-42c6-b514-cd45b04472c0",
                    "type": "sale",
                    "payload": {},
                    "occurredAt": "2026-11-05T05:00:00Z",
                    "unexpected": True,
                }
            ],
        }
    )
    assert not serializer.is_valid()
    assert "unexpected" in serializer.errors["operations"][0]
