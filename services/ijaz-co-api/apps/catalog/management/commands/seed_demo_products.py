from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from apps.catalog.models import Product
from apps.inventory.models import InventoryAdjustment, InventoryStock

DEMO_PRODUCTS = (
    {
        "name": "Premium Basmati Rice",
        "sku": "DEMO-RICE-BASMATI",
        "barcode": "DEMO-RICE-001",
        "unit": "kg",
        "retail_price": Decimal("420.00"),
        "wholesale_price": Decimal("395.00"),
        "quantity": Decimal("125.0000"),
        "reorder_point": Decimal("20.0000"),
    },
    {
        "name": "Super Kernel Basmati Rice",
        "sku": "DEMO-RICE-SUPER-KERNEL",
        "barcode": "DEMO-RICE-002",
        "unit": "kg",
        "retail_price": Decimal("390.00"),
        "wholesale_price": Decimal("365.00"),
        "quantity": Decimal("110.0000"),
        "reorder_point": Decimal("20.0000"),
    },
    {
        "name": "1121 Sella Basmati Rice",
        "sku": "DEMO-RICE-1121-SELLA",
        "barcode": "DEMO-RICE-003",
        "unit": "kg",
        "retail_price": Decimal("365.00"),
        "wholesale_price": Decimal("345.00"),
        "quantity": Decimal("90.0000"),
        "reorder_point": Decimal("15.0000"),
    },
    {
        "name": "IRRI-6 White Rice",
        "sku": "DEMO-RICE-IRRI-6",
        "barcode": "DEMO-RICE-004",
        "unit": "kg",
        "retail_price": Decimal("215.00"),
        "wholesale_price": Decimal("200.00"),
        "quantity": Decimal("180.0000"),
        "reorder_point": Decimal("25.0000"),
    },
    {
        "name": "Desi Ghee (500 g Tin)",
        "sku": "DEMO-GHEE-DESI-500G",
        "barcode": "DEMO-GHEE-001",
        "unit": "tin",
        "retail_price": Decimal("1200.00"),
        "wholesale_price": Decimal("1140.00"),
        "quantity": Decimal("36.0000"),
        "reorder_point": Decimal("6.0000"),
    },
    {
        "name": "Desi Ghee (1 kg Tin)",
        "sku": "DEMO-GHEE-DESI-1KG",
        "barcode": "DEMO-GHEE-002",
        "unit": "tin",
        "retail_price": Decimal("2350.00"),
        "wholesale_price": Decimal("2250.00"),
        "quantity": Decimal("24.0000"),
        "reorder_point": Decimal("5.0000"),
    },
    {
        "name": "Banaspati Ghee (1 kg Pack)",
        "sku": "DEMO-GHEE-BANASPATI-1KG",
        "barcode": "DEMO-GHEE-003",
        "unit": "pack",
        "retail_price": Decimal("620.00"),
        "wholesale_price": Decimal("590.00"),
        "quantity": Decimal("48.0000"),
        "reorder_point": Decimal("8.0000"),
    },
    {
        "name": "Vegetable Cooking Oil (1 L Bottle)",
        "sku": "DEMO-OIL-VEGETABLE-1L",
        "barcode": "DEMO-OIL-001",
        "unit": "bottle",
        "retail_price": Decimal("560.00"),
        "wholesale_price": Decimal("535.00"),
        "quantity": Decimal("48.0000"),
        "reorder_point": Decimal("8.0000"),
    },
    {
        "name": "Canola Cooking Oil (1 L Bottle)",
        "sku": "DEMO-OIL-CANOLA-1L",
        "barcode": "DEMO-OIL-002",
        "unit": "bottle",
        "retail_price": Decimal("690.00"),
        "wholesale_price": Decimal("660.00"),
        "quantity": Decimal("24.0000"),
        "reorder_point": Decimal("6.0000"),
    },
    {
        "name": "Sunflower Cooking Oil (1 L Bottle)",
        "sku": "DEMO-OIL-SUNFLOWER-1L",
        "barcode": "DEMO-OIL-003",
        "unit": "bottle",
        "retail_price": Decimal("740.00"),
        "wholesale_price": Decimal("705.00"),
        "quantity": Decimal("18.0000"),
        "reorder_point": Decimal("5.0000"),
    },
    {
        "name": "Vegetable Cooking Oil (5 L Can)",
        "sku": "DEMO-OIL-VEGETABLE-5L",
        "barcode": "DEMO-OIL-004",
        "unit": "can",
        "retail_price": Decimal("2700.00"),
        "wholesale_price": Decimal("2580.00"),
        "quantity": Decimal("15.0000"),
        "reorder_point": Decimal("4.0000"),
    },
)


class Command(BaseCommand):
    help = "Add sample rice, ghee, and cooking-oil products without changing existing records."

    @transaction.atomic
    def handle(self, *args: object, **options: object) -> None:
        user_model = get_user_model()
        owner = user_model.objects.filter(is_active=True, is_superuser=True).order_by("pk").first()
        created_count = 0

        for data in DEMO_PRODUCTS:
            if Product.objects.filter(sku=data["sku"]).exists():
                continue
            if owner is None:
                raise CommandError(
                    "Create an active super-user account before adding demo products."
                )
            if Product.objects.filter(barcode=data["barcode"]).exists():
                raise CommandError(
                    f"Barcode {data['barcode']} is already assigned; no demo products were added."
                )
            try:
                product = Product.objects.create(
                    name=data["name"],
                    sku=data["sku"],
                    barcode=data["barcode"],
                    unit=data["unit"],
                    retail_price=data["retail_price"],
                    wholesale_price=data["wholesale_price"],
                )
                InventoryStock.objects.create(
                    product=product,
                    quantity=data["quantity"],
                    reorder_point=data["reorder_point"],
                )
                InventoryAdjustment.objects.create(
                    product=product,
                    quantity=data["quantity"],
                    reason="Demo data initial stock",
                    created_by=owner,
                )
            except IntegrityError as exc:
                raise CommandError(
                    "A demo SKU or barcode conflicts with an existing product; "
                    "no demo products were added."
                ) from exc
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created_count} demo products; "
                f"{len(DEMO_PRODUCTS) - created_count} already existed."
            )
        )
