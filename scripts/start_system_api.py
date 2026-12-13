"""Start a loopback-only API with disposable fixtures; never loads the project .env."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "ijaz-co-api"))
os.environ["APP_ENV"] = "Testing"
os.environ["DJANGO_SETTINGS_MODULE"] = "config.postgres_test_settings"

import django
from django.conf import settings
from django.core.management import call_command

if __name__ == "__main__":
    settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(anon="10000/minute", user="10000/minute")
    settings.CSRF_TRUSTED_ORIGINS = ["http://127.0.0.1:18766"]
    django.setup()
    call_command("migrate", verbosity=0)
    from apps.authentication.models import ApplicationUser
    from apps.catalog.models import Product
    from apps.credit.models import CreditAccount
    from apps.customers.models import Customer
    from apps.inventory.models import InventoryStock
    for role, phone in [("owner", "+923001111111"), ("cashier", "+923002222222"), ("customer", "+923003333333")]:
        ApplicationUser.objects.create_user(
            email=f"{role}@example.test", phone=phone, name=f"Test {role}",
            password="Isolated-test-only-938!", roles=[] if role == "owner" else [role],
            is_superuser=role == "owner", is_staff=role != "customer",
        )
    for sku, unit, price in [("TEST-PACK", "pack", "10.00"), ("TEST-RICE", "kg", "1.00")]:
        product = Product.objects.create(name=sku, sku=sku, unit=unit, retail_price=price, wholesale_price=price)
        InventoryStock.objects.create(product=product, quantity="100", reorder_point="1")
    customer = Customer.objects.create(name="Test Credit Customer", phone="03008887766", email="credit@example.test")
    CreditAccount.objects.create(customer=customer, credit_limit="100.00")
    print("Disposable system-test API ready on 127.0.0.1:18765", flush=True)
    call_command("runserver", "127.0.0.1:18765", use_reloader=False, verbosity=0)
