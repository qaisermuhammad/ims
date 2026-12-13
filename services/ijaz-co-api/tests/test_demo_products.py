import uuid
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.authentication.models import ApplicationUser
from apps.catalog.management.commands.seed_demo_products import DEMO_PRODUCTS
from apps.catalog.models import Product
from apps.inventory.models import InventoryAdjustment, InventoryStock

pytestmark = pytest.mark.django_db


def create_owner() -> ApplicationUser:
    return ApplicationUser.objects.create_superuser(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="Strong-Owner-Password-2026!",
        name="Demo Data Owner",
    )


def test_demo_products_are_created_with_audited_opening_stock_and_are_idempotent() -> None:
    owner = create_owner()
    output = StringIO()

    call_command("seed_demo_products", stdout=output)
    assert Product.objects.count() == len(DEMO_PRODUCTS)
    assert InventoryStock.objects.count() == len(DEMO_PRODUCTS)
    adjustments = InventoryAdjustment.objects.all()
    assert adjustments.count() == len(DEMO_PRODUCTS)
    assert set(adjustments.values_list("created_by_id", flat=True)) == {owner.pk}
    assert {"Premium Basmati Rice", "IRRI-6 White Rice"}.issubset(
        set(Product.objects.values_list("name", flat=True))
    )
    assert call_command("seed_demo_products", stdout=StringIO()) is None
    assert Product.objects.count() == len(DEMO_PRODUCTS)
    assert InventoryAdjustment.objects.count() == len(DEMO_PRODUCTS)


def test_demo_products_require_an_active_superuser() -> None:
    with pytest.raises(CommandError, match="active super-user"):
        call_command("seed_demo_products", stdout=StringIO())
    assert Product.objects.count() == 0
