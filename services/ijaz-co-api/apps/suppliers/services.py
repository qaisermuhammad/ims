from __future__ import annotations

import logging
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.catalog.models import WHOLE_UNITS, Product
from apps.contracts.api_utils import page_queryset, record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.inventory.models import InventoryAdjustment, InventoryStock
from apps.suppliers.models import Supplier, SupplierPayment, SupplierPurchase, SupplierPurchaseLine

logger = logging.getLogger("ijaz_co.operations")
CENT = Decimal("0.01")


def supplier_balance(supplier: Supplier) -> Decimal:
    purchases = SupplierPurchase.objects.filter(supplier=supplier).aggregate(
        total=Sum("total_amount")
    )["total"] or Decimal("0.00")
    payments = SupplierPayment.objects.filter(supplier=supplier).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0.00")
    return purchases - payments


def supplier_data(
    supplier: Supplier,
    balance: Decimal | None = None,
    purchased: Decimal | None = None,
    paid: Decimal | None = None,
) -> dict[str, Any]:
    if purchased is None:
        purchased = SupplierPurchase.objects.filter(supplier=supplier).aggregate(
            total=Sum("total_amount")
        )["total"] or Decimal("0.00")
    if paid is None:
        paid = SupplierPayment.objects.filter(supplier=supplier).aggregate(total=Sum("amount"))[
            "total"
        ] or Decimal("0.00")
    return {
        "supplierId": str(supplier.pk),
        "name": supplier.name,
        "phone": supplier.phone,
        "address": supplier.address,
        "totalPurchased": f"{purchased:.2f}",
        "totalPaid": f"{paid:.2f}",
        "outstandingBalance": f"{purchased - paid if balance is None else balance:.2f}",
    }


def list_suppliers(query: dict[str, Any]) -> dict[str, Any]:
    suppliers = Supplier.objects.filter(is_active=True).order_by("name", "supplier_id")
    if query.get("q"):
        suppliers = suppliers.filter(Q(name__icontains=query["q"]) | Q(phone__icontains=query["q"]))
    rows, next_cursor = page_queryset(suppliers, query)
    ids = [row.pk for row in rows]
    purchases = dict(
        SupplierPurchase.objects.filter(supplier_id__in=ids)
        .values("supplier_id")
        .annotate(total=Sum("total_amount"))
        .values_list("supplier_id", "total")
    )
    payments = dict(
        SupplierPayment.objects.filter(supplier_id__in=ids)
        .values("supplier_id")
        .annotate(total=Sum("amount"))
        .values_list("supplier_id", "total")
    )
    return {
        "items": [
            supplier_data(
                row,
                (purchases.get(row.pk) or Decimal("0.00"))
                - (payments.get(row.pk) or Decimal("0.00")),
                purchases.get(row.pk) or Decimal("0.00"),
                payments.get(row.pk) or Decimal("0.00"),
            )
            for row in rows
        ],
        "nextCursor": next_cursor,
    }


def create_supplier(payload: dict[str, Any]) -> dict[str, Any]:
    supplier = Supplier.objects.create(
        name=payload["name"].strip(),
        phone=payload.get("phone", "").strip(),
        address=payload.get("address", "").strip(),
    )
    logger.info(
        "operation_completed",
        extra={"operation": "createSupplier", "supplier_id": str(supplier.pk)},
    )
    return {"supplier": supplier_data(supplier)}


def supplier_ledger(supplier_id: object, limit: int) -> dict[str, Any]:
    supplier = Supplier.objects.filter(pk=supplier_id, is_active=True).first()
    if not supplier:
        raise ApiError(ErrorCode.NOT_FOUND, "Supplier not found", 404)
    purchases = list(
        SupplierPurchase.objects.filter(supplier=supplier).order_by("-created_at", "-purchase_id")[
            :limit
        ]
    )
    payments = list(
        SupplierPayment.objects.filter(supplier=supplier).order_by("-created_at", "-payment_id")[
            :limit
        ]
    )
    events = [
        {
            "entryId": str(purchase.pk),
            "type": "purchase",
            "reference": purchase.invoice_reference,
            "amount": f"{purchase.total_amount:.2f}",
            "method": None,
            "createdAt": timezone.localtime(purchase.created_at).isoformat(),
        }
        for purchase in purchases
    ] + [
        {
            "entryId": str(payment.pk),
            "type": "payment",
            "reference": payment.reference,
            "amount": f"-{payment.amount:.2f}",
            "method": payment.method,
            "createdAt": timezone.localtime(payment.created_at).isoformat(),
        }
        for payment in payments
    ]
    events.sort(key=lambda event: event["createdAt"], reverse=True)
    return {"supplier": supplier_data(supplier), "entries": events[:limit]}


def receive_purchase(
    supplier_id: object,
    payload: dict[str, Any],
    user: Any,
) -> dict[str, Any]:
    invoice_reference = payload["invoiceReference"].strip()
    lines = payload["items"]
    product_ids = sorted((line["productId"] for line in lines), key=str)
    try:
        with transaction.atomic():
            supplier = (
                Supplier.objects.select_for_update().filter(pk=supplier_id, is_active=True).first()
            )
            if not supplier:
                raise ApiError(ErrorCode.NOT_FOUND, "Supplier not found", 404)
            if SupplierPurchase.objects.filter(
                supplier=supplier, invoice_reference=invoice_reference
            ).exists():
                raise ApiError(
                    ErrorCode.CONFLICT,
                    "That supplier invoice reference is already recorded",
                    409,
                )
            products = list(
                Product.objects.select_for_update()
                .filter(product_id__in=product_ids, is_active=True)
                .order_by("product_id")
            )
            products_by_id = {product.pk: product for product in products}
            if len(products_by_id) != len(product_ids):
                raise ApiError(
                    ErrorCode.NOT_FOUND, "One or more active products were not found", 404
                )
            stocks = list(
                InventoryStock.objects.select_for_update()
                .filter(product_id__in=product_ids)
                .order_by("product_id")
            )
            stock_by_id = {stock.product_id: stock for stock in stocks}
            if len(stock_by_id) != len(product_ids):
                raise ApiError(
                    ErrorCode.CONFLICT, "An inventory record is missing for a product", 409
                )

            purchase_lines = []
            total_amount = Decimal("0.00")
            max_money = Decimal("9999999999999.99")
            max_stock = Decimal("99999999.9999")
            for line in lines:
                product = products_by_id[line["productId"]]
                quantity = line["quantity"]
                if (
                    product.unit.casefold() in WHOLE_UNITS
                    and quantity != quantity.to_integral_value()
                ):
                    raise ApiError(
                        ErrorCode.VALIDATION_ERROR,
                        f"{product.name} requires a whole-number quantity",
                        422,
                    )
                line_total = (quantity * line["unitCost"]).quantize(CENT, rounding=ROUND_HALF_UP)
                if line_total > max_money:
                    raise ApiError(
                        ErrorCode.VALIDATION_ERROR, "Purchase line total is too large", 422
                    )
                total_amount += line_total
                if stock_by_id[product.pk].quantity + quantity > max_stock:
                    raise ApiError(
                        ErrorCode.CONFLICT,
                        f"Receiving {product.name} would exceed stock capacity",
                        409,
                    )
                purchase_lines.append((product, quantity, line["unitCost"], line_total))
            if total_amount <= 0 or total_amount > max_money:
                raise ApiError(ErrorCode.VALIDATION_ERROR, "Purchase total must be positive", 422)

            purchase = SupplierPurchase.objects.create(
                supplier=supplier,
                invoice_reference=invoice_reference,
                total_amount=total_amount,
                received_by=user,
            )
            for product, quantity, unit_cost, line_total in purchase_lines:
                SupplierPurchaseLine.objects.create(
                    purchase=purchase,
                    product=product,
                    quantity=quantity,
                    unit_cost=unit_cost,
                    line_total=line_total,
                )
                stock = stock_by_id[product.pk]
                stock.quantity += quantity
                stock.save(update_fields=["quantity", "updated_at"])
                InventoryAdjustment.objects.create(
                    product=product,
                    quantity=quantity,
                    reason=f"Supplier invoice {invoice_reference}",
                    created_by=user,
                )
                record_change(
                    "inventory",
                    product.pk,
                    "updated",
                    {
                        "productId": str(product.pk),
                        "quantity": f"{stock.quantity:.4f}",
                        "unit": product.unit,
                    },
                )
            record_change("supplier", supplier.pk, "updated", supplier_data(supplier))
    except IntegrityError as exc:
        if SupplierPurchase.objects.filter(
            supplier_id=supplier_id, invoice_reference=invoice_reference
        ).exists():
            raise ApiError(
                ErrorCode.CONFLICT,
                "That supplier invoice reference is already recorded",
                409,
            ) from exc
        raise

    logger.info(
        "operation_completed",
        extra={
            "operation": "receiveSupplierPurchase",
            "supplier_id": str(supplier_id),
            "purchase_id": str(purchase.pk),
        },
    )
    return {
        "purchase": {
            "purchaseId": str(purchase.pk),
            "invoiceReference": purchase.invoice_reference,
            "totalAmount": f"{purchase.total_amount:.2f}",
        },
        "supplier": supplier_data(supplier),
    }


def record_payment(supplier_id: object, payload: dict[str, Any], user: Any) -> dict[str, Any]:
    if payload["method"] != "cash":
        raise ApiError(
            ErrorCode.SERVICE_UNAVAILABLE,
            "Electronic payment verification is not configured. Payable was not changed.",
            503,
        )
    reference = (payload.get("reference") or "").strip()
    if not reference:
        from apps.authentication.numbering import next_number

        reference = next_number("PAYMENT")
    with transaction.atomic():
        supplier = (
            Supplier.objects.select_for_update().filter(pk=supplier_id, is_active=True).first()
        )
        if not supplier:
            raise ApiError(ErrorCode.NOT_FOUND, "Supplier not found", 404)
        if SupplierPayment.objects.filter(supplier=supplier, reference=reference).exists():
            raise ApiError(ErrorCode.CONFLICT, "This payment reference was already recorded", 409)
        balance = supplier_balance(supplier)
        amount = payload["amount"]
        if amount <= 0:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Payment must be positive", 422)
        if amount > balance:
            raise ApiError(
                ErrorCode.CONFLICT, "Payment exceeds the outstanding supplier balance", 409
            )
        payment = SupplierPayment.objects.create(
            supplier=supplier,
            amount=amount,
            method=payload["method"],
            reference=reference,
            recorded_by=user,
        )
        new_balance = balance - amount
        record_change("supplier", supplier.pk, "updated", supplier_data(supplier, new_balance))
    logger.info(
        "operation_completed",
        extra={
            "operation": "recordSupplierPayment",
            "supplier_id": str(supplier_id),
            "payment_id": str(payment.pk),
        },
    )
    return {
        "payment": {
            "paymentId": str(payment.pk),
            "amount": f"{payment.amount:.2f}",
            "method": payment.method,
            "reference": payment.reference,
            "createdAt": timezone.localtime(payment.created_at).isoformat(),
        },
        "supplier": supplier_data(supplier, new_balance),
    }
