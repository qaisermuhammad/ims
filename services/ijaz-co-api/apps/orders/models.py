import uuid

from django.conf import settings
from django.db import models


class Order(models.Model):
    order_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice_number = models.CharField(max_length=32, unique=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT)
    status = models.CharField(max_length=16, default="confirmed")
    payment_status = models.CharField(max_length=16, default="pending")
    payment_method = models.CharField(max_length=24)
    total = models.DecimalField(max_digits=15, decimal_places=2)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "commerce_orders"
        indexes = [
            models.Index(
                fields=["customer", "-created_at"],
                name="orders_customer_history_idx",
            )
        ]


class OrderLine(models.Model):
    order_line_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    unit_price = models.DecimalField(max_digits=15, decimal_places=2)
    line_total = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        db_table = "commerce_order_lines"


class Sale(models.Model):
    receipt_snapshot = models.JSONField(null=True, blank=True)
    sale_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receipt_number = models.CharField(max_length=32, unique=True)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, null=True, blank=True
    )
    status = models.CharField(max_length=24, default="accepted")
    total = models.DecimalField(max_digits=15, decimal_places=2)
    payment_method = models.CharField(max_length=24)
    payment_status = models.CharField(max_length=16, default="paid")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pos_sales"
        indexes = [
            models.Index(
                fields=["customer", "-created_at"],
                name="sales_customer_history_idx",
            )
        ]


class SaleLine(models.Model):
    sale_line_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    unit_price = models.DecimalField(max_digits=15, decimal_places=2)
    line_total = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        db_table = "pos_sale_lines"
