from __future__ import annotations

import logging
import uuid
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.authentication.numbering import next_number
from apps.catalog.models import WHOLE_UNITS, Product
from apps.contracts.api_utils import record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.contracts.permissions import has_role
from apps.credit.ledger import post_balanced_pair as post_ledger_pair
from apps.credit.models import CreditAccount, StoredCreditEntry
from apps.customers.models import Customer
from apps.inventory.models import InventoryStock
from apps.orders.models import Order, OrderLine, Sale, SaleLine
from apps.orders.receipt_archive import archive_receipt
from apps.payments.models import Payment

logger = logging.getLogger("ijaz_co.operations")
CENT = Decimal("0.01")


def archive_committed_sale(sale_id):
    try:
        archive_receipt(Sale.objects.get(pk=sale_id))
    except OSError:
        logger.exception("receipt_archive_failed", extra={"sale_id": str(sale_id)})


def list_recent_sales(query: dict[str, Any]) -> dict[str, Any]:
    business_zone = ZoneInfo(settings.DOCUMENT_NUMBER_TIME_ZONE)
    day = query.get("date") or timezone.localtime(timezone.now(), business_zone).date()
    start = datetime.combine(day, time.min, business_zone)
    end = start + timedelta(days=1)
    rows = (
        Sale.objects.select_related("customer", "created_by")
        .filter(created_at__gte=start, created_at__lt=end)
        .order_by("-created_at", "-sale_id")
    )
    return {
        "items": [
            {
                "saleId": str(sale.pk),
                "receiptNumber": sale.receipt_number,
                "receipt": sale.receipt_snapshot,
                "customerName": sale.customer.name if sale.customer else "Walk-in customer",
                "cashierId": (sale.receipt_snapshot or {}).get("cashierId")
                or (str(sale.created_by_id) if sale.created_by_id else None),
                "cashierName": (sale.receipt_snapshot or {}).get("cashierName")
                or (sale.created_by.name if sale.created_by else "Former staff member"),
                "total": f"{sale.total:.2f}",
                "paymentMethod": sale.payment_method,
                "creditAvailableAfter": (sale.receipt_snapshot or {}).get("creditAvailableAfter"),
                "paymentStatus": sale.payment_status,
                "status": sale.status,
                "createdAt": timezone.localtime(sale.created_at).isoformat(),
            }
            for sale in rows
        ],
        "nextCursor": None,
    }


def create_order(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    with transaction.atomic():
        customer = Customer.objects.select_for_update().filter(pk=payload["customerId"]).first()
        if not customer:
            raise ApiError(ErrorCode.NOT_FOUND, "Customer not found", 404)
        if not has_role(user, ("cashier",)) and customer.user_id != user.pk:
            raise ApiError(ErrorCode.FORBIDDEN, "Permission denied", 403)
        lines, total = reserve_stock(payload["items"], customer)
        order_id = uuid.uuid4()
        payment_method = payload["paymentMethod"]
        account = None
        due_date = timezone.now().date() + timedelta(days=30)
        if payment_method == "credit":
            account = get_credit_account(customer, total, due_date)
        order = Order.objects.create(
            order_id=order_id,
            invoice_number=next_number("INVOICE"),
            customer=customer,
            status="confirmed",
            payment_status="due" if account else "paid",
            payment_method=payment_method,
            total=total,
            created_by=user,
        )
        order_lines = create_order_lines(order, lines)
        if account:
            post_credit_charge(account, total, "order", order_id, order_id, due_date)
        else:
            Payment.objects.create(
                recorded_by=user,
                order_id=order_id,
                amount=total,
                method=payment_method,
            )
        data = order_data(order, order_lines)
        record_change("order", order.pk, "created", data)
    logger.info(
        "operation_completed",
        extra={"operation": "createOrder", "order_id": str(order.pk)},
    )
    return {"order": data}


def create_pos_sale(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    if payload["payment"]["method"] not in {"cash", "credit"}:
        raise ApiError(
            ErrorCode.SERVICE_UNAVAILABLE,
            "Electronic payment collection is not configured. "
            "No money has been collected; no sale was recorded.",
            503,
        )
    with transaction.atomic():
        customer = None
        if payload.get("customerId"):
            customer = Customer.objects.select_for_update().filter(pk=payload["customerId"]).first()
            if not customer:
                raise ApiError(ErrorCode.NOT_FOUND, "Customer not found", 404)
        lines, total = reserve_stock(payload["items"], customer)
        payment = payload["payment"]
        if "expectedTotal" in payload and payload["expectedTotal"] != total:
            raise ApiError(
                ErrorCode.CONFLICT,
                "Prices have changed. Refresh products and review the sale total before retrying.",
                409,
            )
        method = payment["method"]
        amount = Decimal(payment.get("amount", total)).quantize(CENT)
        if amount > total:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Payment cannot exceed the sale total", 422)
        cash_received = payment.get("cashReceived")
        if cash_received is not None and cash_received < amount:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR, "Cash received must cover the cash payment", 422
            )
        store_excess = payment.get("storeExcess", False)
        if method == "cash" and amount < total and not customer:
            raise ApiError(
                ErrorCode.VALIDATION_ERROR, "Partial payment requires a registered customer", 422
            )
        if store_excess and (
            not customer or cash_received is None or cash_received <= total or amount != total
        ):
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                "Saving excess cash requires a registered customer and cash above the sale total",
                422,
            )
        if method == "credit" and store_excess:
            raise ApiError(ErrorCode.VALIDATION_ERROR, "Udhaar cannot store cash", 422)
        sale_id = uuid.uuid4()
        account = None
        udhaar_added = Decimal("0.00")
        if method == "credit":
            if amount != total:
                raise ApiError(
                    ErrorCode.VALIDATION_ERROR,
                    "Credit sales must be recorded for the full sale amount",
                    422,
                )
            if not customer:
                raise ApiError(ErrorCode.VALIDATION_ERROR, "Credit sales require a customer", 422)
            due_date = timezone.now().date() + timedelta(days=30)
            account = get_credit_account(customer, total, due_date)
            udhaar_added = total
        elif method == "cash" and amount < total:
            due_date = timezone.now().date() + timedelta(days=30)
            udhaar_added = total - amount
            account = get_credit_account(customer, udhaar_added, due_date)
        stored_credit_added = cash_received - total if store_excess else Decimal("0.00")
        stored_credit_balance = None
        if stored_credit_added:
            deposit_account = (
                CreditAccount.objects.select_for_update().filter(customer=customer).first()
            )
            if not deposit_account:
                raise ApiError(ErrorCode.CONFLICT, "Customer does not have an account", 409)
            StoredCreditEntry.objects.create(
                account=deposit_account, sale_id=sale_id, amount=stored_credit_added
            )
            stored_credit_balance = StoredCreditEntry.objects.filter(
                account=deposit_account
            ).aggregate(total=Sum("amount"))["total"]
        sale = Sale.objects.create(
            sale_id=sale_id,
            receipt_number=next_number("RECEIPT"),
            customer=customer,
            status="accepted",
            total=total,
            payment_method=method,
            payment_status="due" if account else "paid",
            created_by=user,
        )
        sale_lines = create_sale_lines(sale, lines)
        if account:
            post_credit_charge(account, udhaar_added, "sale", sale_id, sale_id, due_date)
        if method == "cash":
            Payment.objects.create(
                recorded_by=user,
                account=None,
                sale_id=sale_id,
                amount=amount,
                method=method,
                reference=payment.get("reference"),
                cash_received=cash_received,
                change_given=Decimal("0.00")
                if store_excess
                else cash_received - amount
                if cash_received is not None
                else None,
            )
        data = sale_data(sale, sale_lines)
        record_change("sale", sale.pk, "created", data)
        logger.info(
            "operation_completed",
            extra={"operation": "createPosSale", "sale_id": str(sale.pk)},
        )
        result = {
            "sale": data,
            "receipt": {
                "receiptNumber": sale.receipt_number,
                "issuedAt": timezone.localtime(sale.created_at).isoformat(),
                "total": f"{sale.total:.2f}",
                "customer": customer.name if customer else "Walk-in customer",
                "cashierId": str(user.pk),
                "cashierName": user.name,
                "payment": method,
                "paymentStatus": sale.payment_status,
                "creditAvailableAfter": f"{account.credit_limit - account.balance:.2f}"
                if account
                else None,
                "paidAmount": f"{amount:.2f}" if method == "cash" else "0.00",
                "udhaarAdded": f"{udhaar_added:.2f}",
                "storedCreditAdded": f"{stored_credit_added:.2f}",
                "storedCreditBalance": f"{stored_credit_balance:.2f}"
                if stored_credit_balance is not None
                else None,
                "reference": payment.get("reference"),
                "cashReceived": f"{cash_received:.2f}" if cash_received is not None else None,
                "change": f"{Decimal('0.00') if store_excess else cash_received - amount:.2f}"
                if cash_received is not None
                else None,
                "items": [
                    {
                        **order_line_data(line),
                        "name": line.product.name,
                        "sku": line.product.sku,
                        "unit": line.product.unit,
                    }
                    for line in sale_lines
                ],
            },
        }
        sale.receipt_snapshot = result["receipt"]
        sale.save(update_fields=["receipt_snapshot"])
        transaction.on_commit(lambda sale_id=sale.pk: archive_committed_sale(sale_id))
        return result


def get_order(order_id: object, user: Any) -> dict[str, Any]:
    order = Order.objects.select_related("customer").filter(pk=order_id).first()
    if not order:
        raise ApiError(ErrorCode.NOT_FOUND, "Order not found", 404)
    if not has_role(user, ("cashier", "accountant")) and order.customer.user_id != user.pk:
        raise ApiError(ErrorCode.FORBIDDEN, "Permission denied", 403)
    return {"order": order_data(order, list(order.items.select_related("product")))}


def reserve_stock(
    requested_items: list[dict[str, Any]], customer: Customer | None
) -> tuple[list[dict[str, Any]], Decimal]:
    quantities: dict[uuid.UUID, Decimal] = {}
    for item in requested_items:
        product_id = item["productId"]
        quantities[product_id] = quantities.get(product_id, Decimal("0")) + item["quantity"]

    products = list(
        Product.objects.select_for_update()
        .filter(product_id__in=sorted(quantities, key=str), is_active=True)
        .order_by("product_id")
    )
    if len(products) != len(quantities):
        raise ApiError(ErrorCode.NOT_FOUND, "One or more products were not found", 404)
    product_by_id = {product.pk: product for product in products}
    stocks = list(
        InventoryStock.objects.select_for_update()
        .filter(product_id__in=sorted(quantities, key=str))
        .order_by("product_id")
    )
    stock_by_id = {stock.product_id: stock for stock in stocks}
    if len(stock_by_id) != len(quantities):
        raise ApiError(ErrorCode.CONFLICT, "Stock is not available for one or more products", 409)

    for product_id, quantity in quantities.items():
        product = product_by_id[product_id]
        stock = stock_by_id[product_id]
        if product.unit.casefold() in WHOLE_UNITS and quantity != quantity.to_integral_value():
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                f"Product {product.sku} must be sold in whole units",
                422,
            )
        if stock.quantity < quantity:
            raise ApiError(
                ErrorCode.CONFLICT,
                f"Insufficient stock for product {product.sku}",
                409,
                {"available": f"{stock.quantity:.4f}"},
            )
        stock.quantity -= quantity
        stock.save(update_fields=["quantity", "updated_at"])
        record_change(
            "inventory",
            product_id,
            "updated",
            {
                "productId": str(product_id),
                "quantity": f"{stock.quantity:.4f}",
                "unit": product.unit,
            },
        )

    verified_wholesale = bool(
        customer and customer.account_type == Customer.AccountType.WHOLESALE_VERIFIED
    )
    lines: list[dict[str, Any]] = []
    total = Decimal("0.00")
    for item in requested_items:
        product = product_by_id[item["productId"]]
        unit_price = product.wholesale_price if verified_wholesale else product.retail_price
        line_total = (item["quantity"] * unit_price).quantize(CENT, rounding=ROUND_HALF_UP)
        lines.append(
            {
                "product": product,
                "quantity": item["quantity"],
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )
        total += line_total
    if total > Decimal("9999999999999.99"):
        raise ApiError(ErrorCode.VALIDATION_ERROR, "Sale total exceeds the supported amount", 422)
    return lines, total.quantize(CENT, rounding=ROUND_HALF_UP)


def get_credit_account(customer: Customer, amount: Decimal, due_date: object) -> CreditAccount:
    account = CreditAccount.objects.select_for_update().filter(customer=customer).first()
    if not account:
        raise ApiError(ErrorCode.CONFLICT, "Customer does not have a credit account", 409)
    if account.status == CreditAccount.Status.BLOCKED:
        raise ApiError(ErrorCode.FORBIDDEN, "Credit account is blocked", 403)
    if account.balance + amount > account.credit_limit:
        raise ApiError(ErrorCode.CONFLICT, "Sale would exceed the available credit limit", 409)
    account.balance += amount
    if account.due_date is None or due_date < account.due_date:
        account.due_date = due_date
    account.save(update_fields=["balance", "due_date", "updated_at"])
    return account


def post_credit_charge(
    account: CreditAccount,
    amount: Decimal,
    source_type: str,
    source_id: uuid.UUID,
    invoice_id: uuid.UUID,
    due_date: object,
) -> None:
    post_ledger_pair(
        account,
        amount,
        "debit",
        source_type,
        source_id,
        invoice_id,
        due_date,
    )


def create_order_lines(order: Order, lines: list[dict[str, Any]]) -> list[OrderLine]:
    rows = [
        OrderLine.objects.create(
            order=order,
            product=line["product"],
            quantity=line["quantity"],
            unit_price=line["unit_price"],
            line_total=line["line_total"],
        )
        for line in lines
    ]
    return rows


def create_sale_lines(sale: Sale, lines: list[dict[str, Any]]) -> list[SaleLine]:
    return [
        SaleLine.objects.create(
            sale=sale,
            product=line["product"],
            quantity=line["quantity"],
            unit_price=line["unit_price"],
            line_total=line["line_total"],
        )
        for line in lines
    ]


def order_line_data(line: Any) -> dict[str, Any]:
    return {
        "productId": str(line.product_id),
        "quantity": f"{line.quantity:.4f}",
        "unitPrice": f"{line.unit_price:.2f}",
        "lineTotal": f"{line.line_total:.2f}",
    }


def order_data(order: Order, lines: list[Any]) -> dict[str, Any]:
    return {
        "orderId": str(order.pk),
        "customerId": str(order.customer_id),
        "status": order.status,
        "items": [order_line_data(line) for line in lines],
        "total": f"{order.total:.2f}",
        "paymentStatus": order.payment_status,
    }


def sale_data(sale: Sale, lines: list[Any]) -> dict[str, Any]:
    return {
        "saleId": str(sale.pk),
        "status": sale.status,
        "items": [order_line_data(line) for line in lines],
        "total": f"{sale.total:.2f}",
    }
