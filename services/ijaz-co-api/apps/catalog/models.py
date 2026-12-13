import uuid

from django.db import models

WHOLE_UNITS = {"each", "ea", "piece", "pieces", "unit", "units", "pack", "bottle", "tin", "can"}


class Product(models.Model):
    product_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    image_url = models.URLField(max_length=1000, blank=True, default="")
    sku = models.CharField(max_length=64, unique=True, db_index=True)
    barcode = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    unit = models.CharField(max_length=32)
    retail_price = models.DecimalField(max_digits=15, decimal_places=2)
    wholesale_price = models.DecimalField(max_digits=15, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_products"
        indexes = [models.Index(fields=["name"], name="catalog_product_name_idx")]
