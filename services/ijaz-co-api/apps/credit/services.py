from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.contracts.api_utils import page_queryset, record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.contracts.permissions import has_role
from apps.credit.ledger import post_balanced_pair
from apps.credit.models import (
    ChangeRecord,
    CreditAccount,
    CreditLedgerEntry,
    CreditLimitRequestRecord,
    RecoveryExport,
    SyncIdempotencyRecord,
)
from apps.customers.models import Customer
from apps.orders.models import Order, Sale
from apps.orders.services import create_pos_sale
from apps.payments.models import Payment
from apps.uploads.models import EvidenceUpload

logger = logging.getLogger("ijaz_co.operations")


def account_data(account: CreditAccount) -> dict[str, Any]:
    status = account.status
    if (
        status != CreditAccount.Status.BLOCKED
        and account.balance > 0
        and account.due_date
        and account.due_date < timezone.now().date()
    ):
        status = CreditAccount.Status.OVERDUE
    return {
        "accountId": str(account.pk),
        "accountNumber": account.account_number,
        "customerId": str(account.customer_id),
        "customerName": account.customer.name,
        "balance": f"{account.balance:.2f}",
        "creditLimit": f"{account.credit_limit:.2f}",
        "dueDate": account.due_date.isoformat() if account.due_date else None,
        "status": status,
    }


def list_accounts(query: dict[str, Any]) -> dict[str, Any]:
    accounts = CreditAccount.objects.select_related("customer").all()
    if query.get("q"):
        accounts = accounts.filter(
            Q(customer__name__icontains=query["q"]) | Q(customer__phone__icontains=query["q"])
        )
    status = query.get("status")
    if status == CreditAccount.Status.BLOCKED:
        accounts = accounts.filter(status=CreditAccount.Status.BLOCKED)
    elif status == CreditAccount.Status.OVERDUE:
        accounts = accounts.exclude(status=CreditAccount.Status.BLOCKED).filter(
            due_date__lt=timezone.now().date(), balance__gt=0
        )
    elif status == CreditAccount.Status.CURRENT:
        accounts = accounts.filter(status=CreditAccount.Status.CURRENT).filter(
            Q(due_date__gte=timezone.now().date()) | Q(due_date__isnull=True) | Q(balance=0)
        )
    rows, next_cursor = page_queryset(accounts, query)
    return {"items": [account_data(row) for row in rows], "nextCursor": next_cursor}


def list_payments(query: dict[str, Any]) -> dict[str, Any]:
    payments = (
        Payment.objects.filter(account__isnull=False)
        .select_related("account__customer", "recorded_by")
        .order_by("-created_at", "-payment_id")
    )
    rows, next_cursor = page_queryset(payments, query)
    return {
        "items": [
            {
                "paymentId": str(payment.pk),
                "accountId": str(payment.account_id),
                "account": payment.account.customer.name,
                "amount": f"{payment.amount:.2f}",
                "method": payment.method,
                "reference": payment.reference,
                "recordedBy": payment.recorded_by.name if payment.recorded_by else None,
                "createdAt": timezone.localtime(payment.created_at).isoformat(),
            }
            for payment in rows
        ],
        "nextCursor": next_cursor,
    }


def record_payment(account_id: object, payload: dict[str, Any], user: Any = None) -> dict[str, Any]:
    if payload["method"] != "cash":
        raise ApiError(
            ErrorCode.SERVICE_UNAVAILABLE,
            "Electronic payment verification is not configured. Balance was not changed.",
            503,
        )
    reference = (payload.get("reference") or "").strip()
    if not reference:
        from apps.authentication.numbering import next_number

        reference = next_number("RECEIPT")
    amount = payload["amount"]
    if amount <= 0:
        raise ApiError(ErrorCode.VALIDATION_ERROR, "Payment must be positive", 422)
    with transaction.atomic():
        account = CreditAccount.objects.select_for_update().filter(pk=account_id).first()
        if not account:
            raise ApiError(ErrorCode.NOT_FOUND, "Credit account not found", 404)
        if Payment.objects.filter(account=account, reference=reference).exists():
            raise ApiError(ErrorCode.CONFLICT, "This receipt reference was already recorded", 409)
        if amount > account.balance:
            raise ApiError(
                ErrorCode.CONFLICT,
                "Payment exceeds the outstanding account balance",
                409,
            )

        allocations = invoice_balances(account)
        outstanding = sum((entry["balance"] for entry in allocations), Decimal("0.00"))
        if account.balance != outstanding:
            raise ApiError(
                ErrorCode.CONFLICT,
                "Ledger and account balances do not reconcile",
                409,
            )

        payment = Payment.objects.create(
            account=account,
            amount=amount,
            method=payload["method"],
            reference=reference,
            recorded_by=user,
        )
        remaining = amount
        for invoice in allocations:
            if remaining <= 0:
                break
            allocated = min(invoice["balance"], remaining)
            post_balanced_pair(
                account,
                allocated,
                "credit",
                "payment",
                payment.pk,
                invoice["invoice_id"],
                invoice["due_date"],
            )
            remaining -= allocated
        account.balance -= amount
        remaining_invoices = invoice_balances(account, lock=True)
        outstanding_invoices = [row for row in remaining_invoices if row["balance"] > 0]
        account.due_date = min(
            (row["due_date"] for row in outstanding_invoices if row["due_date"]),
            default=None,
        )
        if account.status == CreditAccount.Status.BLOCKED:
            if not any(
                row["due_date"] and row["due_date"] < timezone.now().date()
                for row in outstanding_invoices
            ):
                account.status = CreditAccount.Status.CURRENT
                account.block_reason = None
        elif account.due_date and account.due_date < timezone.now().date():
            account.status = CreditAccount.Status.OVERDUE
        else:
            account.status = CreditAccount.Status.CURRENT
        account.save(update_fields=["balance", "due_date", "status", "block_reason", "updated_at"])
        data = {
            "paymentId": str(payment.pk),
            "amount": f"{payment.amount:.2f}",
            "method": payment.method,
            "reference": payment.reference,
            "createdAt": timezone.localtime(payment.created_at).isoformat(),
        }
        record_change("credit_account", account.pk, "updated", account_data(account))
    logger.info(
        "operation_completed",
        extra={"operation": "recordCreditPayment", "account_id": str(account_id)},
    )
    return {"payment": data, "balance": f"{account.balance:.2f}"}


def invoice_balances(account: CreditAccount, *, lock: bool = False) -> list[dict[str, Any]]:
    entries = CreditLedgerEntry.objects.filter(
        account=account,
        invoice_id__isnull=False,
    ).order_by("due_date", "created_at")
    if lock:
        entries = entries.select_for_update()
    balances: dict[uuid.UUID, dict[str, Any]] = {}
    for entry in entries:
        row = balances.setdefault(
            entry.invoice_id,
            {
                "invoice_id": entry.invoice_id,
                "due_date": entry.due_date,
                "balance": Decimal("0.00"),
            },
        )
        row["balance"] += entry.amount if entry.direction == "debit" else -entry.amount
    return [row for row in balances.values() if row["balance"] > 0]


def request_credit_limit(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    with transaction.atomic():
        customer = Customer.objects.select_for_update().filter(pk=payload["customerId"]).first()
        if not customer:
            raise ApiError(ErrorCode.NOT_FOUND, "Customer not found", 404)
        is_staff = has_role(user, ("accountant",))
        if not is_staff and customer.user_id != user.pk:
            raise ApiError(ErrorCode.FORBIDDEN, "Permission denied", 403)
        evidence = list(
            EvidenceUpload.objects.filter(file_id__in=payload["evidenceIds"]).select_related(
                "uploaded_by"
            )
        )
        if len(evidence) != len(set(payload["evidenceIds"])) or any(
            item.purpose != EvidenceUpload.Purpose.CNIC
            or (not is_staff and item.uploaded_by_id != user.pk)
            for item in evidence
        ):
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                "One or more evidence references are invalid",
                422,
            )
        request = CreditLimitRequestRecord.objects.create(
            customer=customer,
            requested_limit=payload["requestedLimit"],
            evidence_ids=[str(value) for value in payload["evidenceIds"]],
        )
    logger.info(
        "operation_completed",
        extra={"operation": "requestCreditLimit", "request_id": str(request.pk)},
    )
    return {
        "request": {
            "requestId": str(request.pk),
            "customerId": str(customer.pk),
            "requestedLimit": f"{request.requested_limit:.2f}",
            "status": request.status,
            "submittedAt": timezone.localtime(request.submitted_at).isoformat(),
        }
    }


def list_recovery_exports(query: dict[str, Any]) -> dict[str, Any]:
    exports = RecoveryExport.objects.all()
    if query.get("status"):
        exports = exports.filter(status=query["status"])
    rows, _ = page_queryset(exports, query)
    return {
        "items": [
            {
                "exportId": str(row.pk),
                "customerId": str(row.customer_id),
                "daysPastDue": row.days_past_due,
                "status": row.status,
                "references": row.references,
            }
            for row in rows
        ]
    }


def submit_sync_operations(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for operation in payload["operations"]:
        results.append(process_sync_operation(payload["clientId"], operation, user))
    return {"results": results}


def process_sync_operation(client_id: str, operation: dict[str, Any], user: Any) -> dict[str, Any]:
    key = operation["idempotencyKey"]
    normalized = json.dumps(operation, sort_keys=True, separators=(",", ":"), default=str)
    payload_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    with transaction.atomic():
        # Serialize a cashier's retries before allocating stock. A unique result record
        # alone is too late: two concurrent requests could otherwise both create sales.
        # Session authentication may supply a SimpleLazyObject, not the model type.
        get_user_model().objects.select_for_update().get(pk=user.pk)
        existing = (
            SyncIdempotencyRecord.objects.select_for_update()
            .filter(client_id=client_id, idempotency_key=key)
            .first()
        )
        if existing:
            if existing.payload_hash != payload_hash:
                raise ApiError(
                    ErrorCode.CONFLICT,
                    "Idempotency key was already used for a different operation",
                    409,
                )
            return existing.result
        try:
            with transaction.atomic():
                if operation["type"] not in {"sale", "pos_sale", "pos-sale"}:
                    raise ApiError(
                        ErrorCode.VALIDATION_ERROR,
                        "Unsupported synchronized operation type",
                        422,
                    )
                from apps.orders.serializers import CreatePosSaleRequestSerializer

                serializer = CreatePosSaleRequestSerializer(data=operation["payload"])
                if not serializer.is_valid():
                    raise ApiError(
                        ErrorCode.VALIDATION_ERROR,
                        "Synchronized sale validation failed",
                        422,
                        serializer.errors,
                    )
                created = create_pos_sale(serializer.validated_data, user)
                result = {
                    "idempotencyKey": str(key),
                    "status": "accepted",
                    "serverRecordId": created["sale"]["saleId"],
                    "conflictCode": None,
                    "receipt": created["receipt"],
                }
        except ApiError as exc:
            result = {
                "idempotencyKey": str(key),
                "status": "rejected",
                "serverRecordId": None,
                "message": str(exc),
                "conflictCode": (
                    exc.code.value
                    if exc.code
                    in {ErrorCode.CONFLICT, ErrorCode.VALIDATION_ERROR, ErrorCode.FORBIDDEN}
                    else ErrorCode.CONFLICT.value
                ),
            }
        try:
            with transaction.atomic():
                SyncIdempotencyRecord.objects.create(
                    client_id=client_id,
                    idempotency_key=key,
                    payload_hash=payload_hash,
                    result=result,
                )
        except IntegrityError:
            duplicate = SyncIdempotencyRecord.objects.filter(
                client_id=client_id, idempotency_key=key
            ).first()
            if duplicate and duplicate.payload_hash == payload_hash:
                return duplicate.result
            raise ApiError(
                ErrorCode.CONFLICT,
                "Idempotency key is already in use",
                409,
            )
    logger.info(
        "operation_completed",
        extra={"operation": "syncOperation", "status": result["status"]},
    )
    return result


def get_sync_changes(cursor: str) -> dict[str, Any]:
    try:
        cursor_id = int(cursor)
        if cursor_id < 0:
            raise ValueError
    except ValueError as exc:
        raise ApiError(
            ErrorCode.BAD_REQUEST,
            "The synchronization cursor is invalid",
            400,
            {"cursor": ["Expected a non-negative numeric cursor."]},
        ) from exc
    changes = list(ChangeRecord.objects.filter(pk__gt=cursor_id).order_by("pk")[:501])
    if len(changes) > 500:
        changes = changes[:500]
    latest_change = ChangeRecord.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
    next_cursor = str(changes[-1].pk) if changes else str(max(cursor_id, latest_change))
    return {
        "changes": [
            {
                "entityType": row.entity_type,
                "entityId": str(row.entity_id),
                "changeType": row.change_type,
                "changedAt": timezone.localtime(row.changed_at).isoformat(),
                "data": row.data,
            }
            for row in changes
        ],
        "nextCursor": next_cursor,
    }


def block_account(account_id: uuid.UUID, reason: str) -> None:
    with transaction.atomic():
        account = CreditAccount.objects.select_for_update().get(pk=account_id)
        if account.status != CreditAccount.Status.BLOCKED:
            account.status = CreditAccount.Status.BLOCKED
            account.block_reason = reason[:256]
            account.save(update_fields=["status", "block_reason", "updated_at"])
            record_change("credit_account", account.pk, "updated", account_data(account))


def create_recovery_export(
    account_id: uuid.UUID,
    customer_id: uuid.UUID,
    days_past_due: int,
    references: list[str],
    generated_for: date,
) -> RecoveryExport:
    with transaction.atomic():
        account = CreditAccount.objects.select_for_update().get(pk=account_id)
        export, _ = RecoveryExport.objects.get_or_create(
            account=account,
            generated_for=generated_for,
            defaults={
                "customer_id": customer_id,
                "days_past_due": days_past_due,
                "references": references,
            },
        )
        return export


@transaction.atomic
def account_statement(account_id: object) -> dict[str, Any]:
    from django.db.models import Case, DecimalField, F, Sum, When, Window

    account = (
        CreditAccount.objects.select_for_update(of=("self",))
        .select_related("customer")
        .filter(pk=account_id)
        .first()
    )
    if not account:
        raise ApiError(ErrorCode.NOT_FOUND, "Credit account not found", 404)
    entries = CreditLedgerEntry.objects.filter(account=account)
    totals = entries.aggregate(
        debits=Sum("amount", filter=Q(direction="debit")),
        credits=Sum("amount", filter=Q(direction="credit")),
    )
    debits = totals["debits"] or Decimal("0.00")
    credits = totals["credits"] or Decimal("0.00")
    signed = Case(
        When(direction="debit", then=F("amount")),
        default=-F("amount"),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )
    rows = list(
        entries.annotate(
            running=Window(
                expression=Sum(signed), order_by=[F("created_at").asc(), F("ledger_entry_id").asc()]
            )
        ).order_by("-created_at", "-ledger_entry_id")[:100]
    )
    references = dict(
        Payment.objects.filter(
            pk__in=[row.source_id for row in rows if row.source_type == "payment"]
        ).values_list("pk", "reference")
    )
    invoice_ids = [row.invoice_id for row in rows if row.invoice_id]
    invoice_references = dict(
        Order.objects.filter(pk__in=invoice_ids).values_list("pk", "invoice_number")
    )
    invoice_references.update(
        Sale.objects.filter(pk__in=invoice_ids).values_list("pk", "receipt_number")
    )
    return {
        "account": account_data(account),
        "totalDebits": f"{debits:.2f}",
        "totalCredits": f"{credits:.2f}",
        "ledgerBalance": f"{debits - credits:.2f}",
        "reconciled": account.balance == debits - credits,
        "hasMore": entries.count() > len(rows),
        "entries": [
            {
                "entryId": str(row.pk),
                "source": row.source_type,
                "reference": (
                    references.get(row.source_id)
                    or invoice_references.get(row.invoice_id)
                    or str(row.invoice_id or row.source_id)
                ),
                "debit": f"{row.amount if row.direction == 'debit' else Decimal('0'):.2f}",
                "credit": f"{row.amount if row.direction == 'credit' else Decimal('0'):.2f}",
                "balance": f"{row.running:.2f}",
                "createdAt": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }
