from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone


def next_number(prefix: str, *, dated: bool = True) -> str:
    """Allocate persistent numbers under a database lock; never use row counts."""
    from apps.authentication.models import NumberSequence

    day = (
        timezone.now().astimezone(ZoneInfo(settings.DOCUMENT_NUMBER_TIME_ZONE)).strftime("%Y%m%d")
        if dated
        else ""
    )
    key = f"{prefix}{day}"
    with transaction.atomic():
        NumberSequence.objects.get_or_create(key=key)
        sequence = NumberSequence.objects.select_for_update().get(pk=key)
        sequence.value += 1
        sequence.save(update_fields=["value"])
        return f"{key}-{sequence.value:03d}" if dated else f"{key}{sequence.value:02d}"
