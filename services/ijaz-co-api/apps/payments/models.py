import uuid

from django.conf import settings
from django.db import models


class Payment(models.Model):
    payment_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        "credit.CreditAccount", on_delete=models.PROTECT, null=True, blank=True
    )
    order_id = models.UUIDField(null=True, blank=True)
    sale_id = models.UUIDField(null=True, blank=True)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    cash_received = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    change_given = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    method = models.CharField(max_length=24)
    reference = models.CharField(max_length=160, null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payments"
        indexes = [
            models.Index(
                fields=["account", "-created_at"],
                name="payment_account_history_idx",
            )
        ]
