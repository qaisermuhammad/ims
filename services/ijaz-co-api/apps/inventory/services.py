from __future__ import annotations

import logging
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import WHOLE_UNITS, Product
from apps.contracts.api_utils import page_queryset, record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.inventory.models import InventoryAdjustment, InventoryStock

logger = logging.getLogger("ijaz_co.operations")


def inventory_data(stock: InventoryStock) -> dict[str, Any]:
    product = stock.product
    return {
        "productId": str(product.pk),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "imageUrl": product.image_url,
        "barcode": product.barcode,
        "quantity": f"{stock.quantity:.4f}",
        "unit": product.unit,
        "reorderPoint": f"{stock.reorder_point:.4f}",
    }


def list_inventory(query: dict[str, Any]) -> dict[str, Any]:
    stocks = InventoryStock.objects.select_related("product").filter(product__is_active=True)
    if query.get("q"):
        stocks = stocks.filter(
            Q(product__name__icontains=query["q"])
            | Q(product__sku__icontains=query["q"])
            | Q(product__barcode__icontains=query["q"])
        )
    if query.get("sku"):
        stocks = stocks.filter(product__sku__iexact=query["sku"])
    if query.get("barcode"):
        stocks = stocks.filter(product__barcode=query["barcode"])
    if query.get("unit"):
        stocks = stocks.filter(product__unit__iexact=query["unit"])
    rows, next_cursor = page_queryset(stocks, query)
    return {"items": [inventory_data(stock) for stock in rows], "nextCursor": next_cursor}


def adjust_inventory(
    product_id: object,
    payload: dict[str, Any],
    user: Any,
) -> dict[str, Any]:
    with transaction.atomic():
        product = Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
        if not product:
            raise ApiError(ErrorCode.NOT_FOUND, "Product not found", 404)
        if payload["unit"].casefold() != product.unit.casefold():
            raise ApiError(ErrorCode.CONFLICT, "Adjustment unit does not match product unit", 409)
        stock = InventoryStock.objects.select_for_update().filter(product=product).first()
        if not stock:
            raise ApiError(ErrorCode.NOT_FOUND, "Inventory record not found", 404)
        new_quantity = stock.quantity + payload["quantity"]
        if (
            product.unit.casefold() in WHOLE_UNITS
            and new_quantity != new_quantity.to_integral_value()
        ):
            raise ApiError(
                ErrorCode.VALIDATION_ERROR, "Packaged products require whole quantities", 422
            )
        if new_quantity < 0:
            raise ApiError(ErrorCode.CONFLICT, "Adjustment would make stock negative", 409)
        stock.quantity = new_quantity
        stock.save(update_fields=["quantity", "updated_at"])
        adjustment = InventoryAdjustment.objects.create(
            product=product,
            quantity=payload["quantity"],
            reason=payload["reason"],
            created_by=user,
        )
        item = inventory_data(stock)
        record_change("inventory", product.pk, "updated", item)
    logger.info(
        "operation_completed",
        extra={"operation": "adjustInventory", "product_id": str(product_id)},
    )
    return {
        "item": item,
        "adjustment": {
            "adjustmentId": str(adjustment.pk),
            "quantity": f"{adjustment.quantity:.4f}",
            "reason": adjustment.reason,
            "createdAt": timezone.localtime(adjustment.created_at).isoformat(),
        },
    }
