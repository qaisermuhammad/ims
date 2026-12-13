import uuid

from django.conf import settings
from django.db import models


class EvidenceUpload(models.Model):
    class Purpose(models.TextChoices):
        CNIC = "cnic_evidence"
        PAYMENT = "payment_evidence"

    file_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=64)
    size_bytes = models.PositiveBigIntegerField()
    blob_name = models.CharField(max_length=512, null=True, blank=True, unique=True)
    status = models.CharField(max_length=16, default="pending")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "evidence_uploads"
        indexes = [models.Index(fields=["purpose", "created_at"], name="evidence_purpose_idx")]
