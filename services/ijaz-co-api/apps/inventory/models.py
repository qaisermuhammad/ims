import uuid

from django.conf import settings
from django.db import models


class InventoryStock(models.Model):
    product = models.OneToOneField(
        "catalog.Product", primary_key=True, on_delete=models.PROTECT, related_name="stock"
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    reorder_point = models.DecimalField(max_digits=12, decimal_places=4, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inventory_stock"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="stock_nonnegative"),
            models.CheckConstraint(
                condition=models.Q(reorder_point__gte=0), name="stock_reorder_nonnegative"
            ),
        ]


class InventoryAdjustment(models.Model):
    adjustment_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    reason = models.CharField(max_length=500)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventory_adjustments"
        indexes = [
            models.Index(
                fields=["product", "-created_at"],
                name="inventory_adj_history_idx",
            )
        ]
