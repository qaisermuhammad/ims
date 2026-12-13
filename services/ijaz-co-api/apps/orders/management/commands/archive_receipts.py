"""Rebuild year/month receipt files from the authoritative sale snapshots."""

from django.core.management.base import BaseCommand

from apps.orders.models import Sale
from apps.orders.receipt_archive import archive_receipt


class Command(BaseCommand):
    help = "Archive every stored POS receipt under year/month folders."

    def handle(self, *args, **options):
        count = 0
        sales = Sale.objects.exclude(receipt_snapshot__isnull=True).iterator()
        for sale in sales:
            archive_receipt(sale)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Archived {count} receipts."))
