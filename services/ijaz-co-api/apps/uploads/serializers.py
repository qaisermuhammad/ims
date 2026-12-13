from django.conf import settings
from rest_framework import serializers

from apps.contracts.serializers import StrictSerializer


class UploadFileMetadataSerializer(StrictSerializer):
    fileName = serializers.CharField(min_length=1, max_length=255)
    contentType = serializers.ChoiceField(
        choices=("image/jpeg", "image/png", "application/pdf")
    )
    sizeBytes = serializers.IntegerField(min_value=1, max_value=settings.MAX_UPLOAD_BYTES)


class CreateUploadRequestSerializer(StrictSerializer):
    purpose = serializers.ChoiceField(choices=("cnic_evidence", "payment_evidence"))
    fileMetadata = UploadFileMetadataSerializer()
