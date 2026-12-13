from __future__ import annotations

import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import models, transaction
from django.utils import timezone


class ApplicationUserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email: str, password: str, **extra_fields: object) -> "ApplicationUser":
        phone = extra_fields.pop("phone", None)
        if not email or not email.strip():
            raise ValueError("An email address is required")
        if not isinstance(phone, str) or not phone.strip():
            raise ValueError("A phone number is required")
        user = self.model(
            email=email.strip().casefold(),
            phone=phone.strip(),
            **extra_fields,
        )
        user.clean()
        if user.is_superuser:
            validate_password(password, user)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self, email: str, password: str, **extra_fields: object
    ) -> "ApplicationUser":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("roles", ["owner"])
        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True")
        return self.create_user(email, password, **extra_fields)


class NumberSequence(models.Model):
    key = models.CharField(max_length=48, primary_key=True)
    value = models.PositiveBigIntegerField(default=0)


class ApplicationUser(AbstractBaseUser, PermissionsMixin):
    user_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_code = models.CharField(max_length=48, unique=True, null=True, editable=False)
    phone = models.CharField(max_length=32, unique=True, db_index=True)
    phone_country = models.CharField(max_length=2, default="PK")
    phone_verified = models.BooleanField(default=False)
    email = models.EmailField(max_length=254, unique=True)
    email_verified = models.BooleanField(default=False)
    name = models.CharField(max_length=160)
    roles = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    token_version = models.PositiveIntegerField(default=0)
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    login_locked_until = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = ApplicationUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["phone", "name"]

    def save(self, *args, **kwargs):
        from apps.authentication.numbering import next_number
        from apps.contracts.permissions import user_role

        prefix = (user_role(self) or "user").upper()
        with transaction.atomic(using=kwargs.get("using") or self._state.db or "default"):
            if not self.user_code or not self.user_code.startswith(prefix):
                self.user_code = next_number(prefix, dated=False)
                if kwargs.get("update_fields") is not None:
                    kwargs["update_fields"] = set(kwargs["update_fields"]) | {"user_code"}
            super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        from apps.authentication.phone_numbers import normalize_phone
        from apps.contracts.errors import ApiError

        self.email = (self.email or "").strip().casefold()
        validate_email(self.email)
        try:
            self.phone = normalize_phone(self.phone or "", self.phone_country)
        except ApiError as exc:
            raise ValidationError({"phone": "Enter a valid phone number for the country."}) from exc

    class Meta:
        db_table = "application_users"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(email__regex=r"^\s*$"),
                name="application_users_email_required",
            ),
            models.CheckConstraint(
                condition=~models.Q(phone__regex=r"^\s*$"),
                name="application_users_phone_required",
            ),
            models.UniqueConstraint(
                models.functions.Lower("email"),
                condition=models.Q(email__isnull=False),
                name="application_users_email_ci_unique",
            ),
        ]

    def __str__(self) -> str:
        return self.email


class ContactVerificationChallenge(models.Model):
    class Purpose(models.TextChoices):
        EMAIL = "email", "Email verification"
        PHONE = "phone", "Phone verification"
        PASSWORD_RESET = "password_reset", "Password reset"

    challenge_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "authentication.ApplicationUser",
        on_delete=models.CASCADE,
        related_name="verification_challenges",
    )
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    delivery_channel = models.CharField(
        max_length=5, choices=[("email", "Email"), ("phone", "Phone")], default="email"
    )
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "contact_verification_challenges"
        indexes = [models.Index(fields=["user", "purpose", "-created_at"])]


class UserAdministrationAudit(models.Model):
    actor = models.ForeignKey(
        ApplicationUser, on_delete=models.PROTECT, related_name="admin_actions"
    )
    target = models.ForeignKey(
        ApplicationUser, on_delete=models.PROTECT, related_name="admin_changes"
    )
    action = models.CharField(max_length=20)
    changed_fields = models.JSONField(default=list)
    reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "user_administration_audit"
