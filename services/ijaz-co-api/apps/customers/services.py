from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.contracts.api_utils import page_queryset, record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.contracts.permissions import has_role
from apps.credit.models import CreditAccount
from apps.customers.models import Customer, WholesaleReview
from apps.uploads.models import EvidenceUpload

logger = logging.getLogger("ijaz_co.operations")


def list_customers(query: dict[str, Any]) -> dict[str, Any]:
    customers = Customer.objects.select_related("credit_account").all()
    if query.get("q"):
        customers = customers.filter(
            Q(name__icontains=query["q"])
            | Q(phone__icontains=query["q"])
            | Q(email__icontains=query["q"])
        )
    rows, next_cursor = page_queryset(customers, query)
    return {"items": [customer_data(customer) for customer in rows], "nextCursor": next_cursor}


def create_customer(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        with transaction.atomic():
            customer = Customer.objects.create(
                name=payload["name"],
                phone=payload["phone"].strip(),
                email=payload.get("email"),
            )
            CreditAccount.objects.create(
                customer=customer,
                credit_limit=settings.CREDIT_RETAIL_LIMIT,
            )
            data = customer_data(customer)
            record_change("customer", customer.pk, "created", data)
    except IntegrityError as exc:
        raise ApiError(
            ErrorCode.CONFLICT,
            "A customer with this phone or email already exists",
            409,
        ) from exc
    logger.info(
        "operation_completed",
        extra={"operation": "createCustomer", "customer_id": str(customer.pk)},
    )
    return {"customer": data}


def submit_wholesale_review(
    customer_id: object, payload: dict[str, Any], user: Any
) -> dict[str, Any]:
    with transaction.atomic():
        customer = Customer.objects.select_for_update().filter(pk=customer_id).first()
        if not customer:
            raise ApiError(ErrorCode.NOT_FOUND, "Customer not found", 404)
        is_staff = has_role(user, ("accountant",))
        if not is_staff and customer.user_id != user.pk:
            raise ApiError(ErrorCode.FORBIDDEN, "Permission denied", 403)
        evidence = list(
            EvidenceUpload.objects.filter(file_id__in=payload["evidence"]).select_related(
                "uploaded_by"
            )
        )
        if len(evidence) != len(set(payload["evidence"])) or any(
            upload.purpose != EvidenceUpload.Purpose.CNIC
            or (not is_staff and upload.uploaded_by_id != user.pk)
            for upload in evidence
        ):
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                "CNIC evidence references are invalid",
                422,
            )
        review = WholesaleReview.objects.create(
            customer=customer,
            business_details=payload["businessDetails"],
            evidence_ids=[str(value) for value in payload["evidence"]],
        )
        customer.account_type = Customer.AccountType.WHOLESALE_PENDING
        customer.save(update_fields=["account_type", "updated_at"])
        record_change("customer", customer.pk, "updated", customer_data(customer))
    logger.info(
        "operation_completed",
        extra={"operation": "submitWholesaleReview", "customer_id": str(customer.pk)},
    )
    return {
        "review": {
            "reviewId": str(review.pk),
            "status": review.status,
            "submittedAt": timezone.localtime(review.submitted_at).isoformat(),
        }
    }


def customer_data(customer: Customer) -> dict[str, Any]:
    try:
        account = customer.credit_account
    except CreditAccount.DoesNotExist:
        account = None
    stored_balance = (
        (account.stored_credit_entries.aggregate(total=Sum("amount"))["total"] or 0)
        if account
        else 0
    )
    return {
        "customerId": str(customer.pk),
        "name": customer.name,
        "phone": customer.phone,
        "email": customer.email,
        "accountType": customer.account_type,
        "credit": None
        if account is None
        else {
            "outstanding": str(account.balance),
            "limit": str(account.credit_limit),
            "available": str(account.credit_limit - account.balance),
            "status": account.status,
            "dueDate": account.due_date.isoformat() if account.due_date else None,
            "storedBalance": f"{stored_balance:.2f}",
            "netBalance": f"{stored_balance - account.balance:.2f}",
        },
    }
