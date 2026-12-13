from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.db import transaction

from apps.contracts.errors import ApiError, ErrorCode
from apps.uploads.models import EvidenceUpload

logger = logging.getLogger("ijaz_co.operations")
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "application/pdf"}


def create_upload(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    metadata = payload["fileMetadata"]
    if metadata["contentType"] not in ALLOWED_CONTENT_TYPES:
        raise ApiError(
            ErrorCode.VALIDATION_ERROR,
            "Unsupported evidence MIME type",
            422,
        )
    if metadata["sizeBytes"] > settings.MAX_UPLOAD_BYTES:
        raise ApiError(
            ErrorCode.PAYLOAD_TOO_LARGE,
            "Evidence exceeds the configured size limit",
            413,
        )
    with transaction.atomic():
        upload = EvidenceUpload.objects.create(
            purpose=payload["purpose"],
            file_name=metadata["fileName"],
            content_type=metadata["contentType"],
            size_bytes=metadata["sizeBytes"],
            uploaded_by=user,
        )
    logger.info(
        "operation_completed",
        extra={"operation": "createUpload", "file_id": str(upload.pk)},
    )
    return {"fileId": str(upload.pk), "status": upload.status}
