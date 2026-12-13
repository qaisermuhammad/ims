from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class Supplier(models.Model):
    supplier_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=32, blank=True)
    address = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "suppliers"
        indexes = [models.Index(fields=["name"], name="supplier_name_idx")]


class SupplierPurchase(models.Model):
    purchase_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")
    invoice_reference = models.CharField(max_length=64)
    total_amount = models.DecimalField(max_digits=15, decimal_places=2)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "supplier_purchases"
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "invoice_reference"], name="supplier_invoice_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(total_amount__gt=0), name="supplier_purchase_total_positive"
            ),
        ]
        indexes = [models.Index(fields=["supplier", "-created_at"], name="supplier_purchase_idx")]


class SupplierPurchaseLine(models.Model):
    purchase_line_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase = models.ForeignKey(SupplierPurchase, on_delete=models.PROTECT, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    unit_cost = models.DecimalField(max_digits=15, decimal_places=2)
    line_total = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        db_table = "supplier_purchase_lines"
        constraints = [
            models.UniqueConstraint(
                fields=["purchase", "product"], name="supplier_purchase_product_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="purchase_qty_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gt=0), name="purchase_cost_positive"
            ),
        ]


class SupplierPayment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank", "Bank transfer"
        JAZZCASH = "jazzcash", "JazzCash"

    payment_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    method = models.CharField(max_length=16, choices=Method.choices)
    reference = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "supplier_payments"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="supplier_payment_positive"
            )
        ]
        indexes = [models.Index(fields=["supplier", "-created_at"], name="supplier_payment_idx")]
