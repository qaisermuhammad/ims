import uuid

from django.db import models


class CreditAccount(models.Model):
    class Status(models.TextChoices):
        CURRENT = "current"
        OVERDUE = "overdue"
        BLOCKED = "blocked"

    account_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account_number = models.CharField(max_length=48, unique=True, null=True, editable=False)
    customer = models.OneToOneField(
        "customers.Customer", on_delete=models.PROTECT, related_name="credit_account"
    )
    balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    credit_limit = models.DecimalField(max_digits=15, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CURRENT)
    block_reason = models.CharField(max_length=256, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        from django.db import transaction

        from apps.authentication.numbering import next_number

        with transaction.atomic():
            if not self.account_number:
                self.account_number = next_number("ACCOUNT", dated=False)
                if kwargs.get("update_fields") is not None:
                    kwargs["update_fields"] = set(kwargs["update_fields"]) | {"account_number"}
            super().save(*args, **kwargs)

    class Meta:
        db_table = "credit_accounts"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance__gte=0), name="credit_balance_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(credit_limit__gte=0), name="credit_limit_nonnegative"
            ),
        ]
        indexes = [models.Index(fields=["status", "due_date"], name="credit_due_status_idx")]


class StoredCreditEntry(models.Model):
    entry_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        CreditAccount, on_delete=models.PROTECT, related_name="stored_credit_entries"
    )
    sale_id = models.UUIDField()
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "stored_credit_entries"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="stored_credit_positive")
        ]


class CreditLedgerEntry(models.Model):
    class Direction(models.TextChoices):
        DEBIT = "debit"
        CREDIT = "credit"

    ledger_entry_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        CreditAccount, on_delete=models.PROTECT, null=True, blank=True, related_name="entries"
    )
    direction = models.CharField(max_length=8, choices=Direction.choices)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    source_type = models.CharField(max_length=24)
    source_id = models.UUIDField()
    invoice_id = models.UUIDField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    reversal_of = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversals"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "credit_ledger_entries"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="ledger_amount_positive",
            )
        ]
        indexes = [
            models.Index(
                fields=["account", "invoice_id", "due_date"],
                name="ledger_account_due_idx",
            ),
            models.Index(fields=["source_type", "source_id"], name="ledger_source_idx"),
        ]

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError("Credit ledger entries are immutable; append a reversal instead")
        super().save(*args, **kwargs)

    def delete(self, *args: object, **kwargs: object) -> tuple[int, dict[str, int]]:
        raise ValueError("Credit ledger entries are immutable; append a reversal instead")


class CreditLimitRequestRecord(models.Model):
    request_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT)
    requested_limit = models.DecimalField(max_digits=15, decimal_places=2)
    evidence_ids = models.JSONField()
    status = models.CharField(max_length=16, default="pending")
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "credit_limit_requests"
        indexes = [
            models.Index(
                fields=["customer", "-submitted_at"],
                name="credit_request_history_idx",
            )
        ]


class RecoveryExport(models.Model):
    export_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT)
    account = models.ForeignKey(CreditAccount, on_delete=models.PROTECT)
    days_past_due = models.PositiveIntegerField()
    status = models.CharField(max_length=16, default="pending_review")
    references = models.JSONField(default=list)
    blob_url = models.URLField(max_length=1024, null=True, blank=True)
    generated_for = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "credit_recovery_exports"
        constraints = [
            models.UniqueConstraint(
                fields=["account", "generated_for"], name="recovery_account_day_unique"
            )
        ]


class SyncIdempotencyRecord(models.Model):
    record_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client_id = models.CharField(max_length=128)
    idempotency_key = models.UUIDField()
    payload_hash = models.CharField(max_length=64)
    result = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sync_idempotency_records"
        constraints = [
            models.UniqueConstraint(
                fields=["client_id", "idempotency_key"], name="sync_idempotency_unique"
            )
        ]


class ChangeRecord(models.Model):
    entity_type = models.CharField(max_length=48)
    entity_id = models.UUIDField()
    change_type = models.CharField(max_length=16)
    data = models.JSONField(null=True, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sync_change_records"
        indexes = [models.Index(fields=["id", "changed_at"], name="sync_change_cursor_idx")]


class ReminderOutbox(models.Model):
    account = models.ForeignKey(CreditAccount, on_delete=models.PROTECT)
    invoice_id = models.UUIDField()
    reminder_on = models.DateField()
    status = models.CharField(max_length=16, default="queued")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "credit_reminder_outbox"
        constraints = [
            models.UniqueConstraint(
                fields=["account", "invoice_id", "reminder_on"],
                name="credit_reminder_daily_unique",
            )
        ]
