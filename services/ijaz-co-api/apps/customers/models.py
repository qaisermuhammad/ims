import uuid

from django.conf import settings
from django.db import models


class Customer(models.Model):
    class AccountType(models.TextChoices):
        RETAIL = "retail"
        WHOLESALE_PENDING = "wholesale_pending"
        WHOLESALE_VERIFIED = "wholesale_verified"

    customer_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160)
    phone = models.CharField(max_length=32, unique=True, db_index=True)
    email = models.EmailField(max_length=254, null=True, blank=True, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_profile",
    )
    account_type = models.CharField(
        max_length=32, choices=AccountType.choices, default=AccountType.RETAIL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "customers"


class WholesaleReview(models.Model):
    review_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="reviews")
    business_details = models.JSONField()
    evidence_ids = models.JSONField()
    status = models.CharField(max_length=16, default="pending")
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wholesale_reviews"
