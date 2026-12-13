"""Materialize immutable database receipt snapshots as a year/month file archive."""

import json
import os
import re
import tempfile
from calendar import month_name
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def archive_receipt(sale):
    """Write a receipt atomically; rerunning this from the database is safe."""
    root = Path(settings.RECEIPT_ARCHIVE_ROOT)
    local_date = timezone.localtime(
        sale.created_at, ZoneInfo(settings.DOCUMENT_NUMBER_TIME_ZONE)
    ).date()
    year = root / str(local_date.year)
    for month in month_name[1:]:
        (year / month).mkdir(parents=True, exist_ok=True)
    safe_number = re.sub(r"[^A-Za-z0-9_-]", "_", sale.receipt_number)
    filename = f"{local_date.isoformat()}_{safe_number}.json"
    destination = year / month_name[local_date.month] / filename
    payload = json.dumps(sale.receipt_snapshot, ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=destination.parent, delete=False
    ) as output:
        temporary = Path(output.name)
        output.write(payload)
    try:
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination
