from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from django.db import transaction

from apps.contracts.errors import ApiError, ErrorCode
from apps.credit.models import CreditAccount, CreditLedgerEntry


def post_balanced_pair(
    account: CreditAccount | None,
    amount: Decimal,
    direction: str,
    source_type: str,
    source_id: uuid.UUID,
    invoice_id: uuid.UUID | None,
    due_date: date | None,
) -> tuple[CreditLedgerEntry, CreditLedgerEntry]:
    if amount <= 0:
        raise ApiError(ErrorCode.VALIDATION_ERROR, "Ledger amount must be positive", 422)
    account_entry = CreditLedgerEntry.objects.create(
        account=account,
        direction=direction,
        amount=amount,
        source_type=source_type,
        source_id=source_id,
        invoice_id=invoice_id,
        due_date=due_date,
    )
    counterpart = CreditLedgerEntry.objects.create(
        account=None,
        direction="credit" if direction == "debit" else "debit",
        amount=amount,
        source_type=source_type,
        source_id=source_id,
        invoice_id=invoice_id,
        due_date=due_date,
    )
    return account_entry, counterpart


def reverse_ledger_entry(entry_id: uuid.UUID) -> list[CreditLedgerEntry]:
    with transaction.atomic():
        original = CreditLedgerEntry.objects.select_for_update().filter(pk=entry_id).first()
        if not original:
            raise ApiError(ErrorCode.NOT_FOUND, "Ledger entry not found", 404)
        if original.account_id is None:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Reverse an account ledger entry", 422)
        if CreditLedgerEntry.objects.filter(reversal_of=original).exists():
            raise ApiError(ErrorCode.CONFLICT, "Ledger entry was already reversed", 409)

        account = CreditAccount.objects.select_for_update().get(pk=original.account_id)
        counterpart = (
            CreditLedgerEntry.objects.select_for_update()
            .filter(
                account__isnull=True,
                source_type=original.source_type,
                source_id=original.source_id,
                invoice_id=original.invoice_id,
                amount=original.amount,
                direction="credit" if original.direction == "debit" else "debit",
                reversal_of__isnull=True,
            )
            .first()
        )
        if not counterpart:
            raise ApiError(ErrorCode.CONFLICT, "The balanced ledger counterpart is missing", 409)
        reversal_id = uuid.uuid4()
        reversed_account = CreditLedgerEntry.objects.create(
            account=account,
            direction="credit" if original.direction == "debit" else "debit",
            amount=original.amount,
            source_type="reversal",
            source_id=reversal_id,
            invoice_id=original.invoice_id,
            due_date=original.due_date,
            reversal_of=original,
        )
        reversed_counterpart = CreditLedgerEntry.objects.create(
            account=None,
            direction="debit" if counterpart.direction == "credit" else "credit",
            amount=counterpart.amount,
            source_type="reversal",
            source_id=reversal_id,
            invoice_id=counterpart.invoice_id,
            due_date=counterpart.due_date,
            reversal_of=counterpart,
        )
        if original.direction == "debit":
            account.balance -= original.amount
        else:
            account.balance += original.amount
        if account.balance < 0:
            raise ApiError(
                ErrorCode.CONFLICT,
                "Reversal would make the account balance negative",
                409,
            )
        account.save(update_fields=["balance", "updated_at"])
        return [reversed_account, reversed_counterpart]
