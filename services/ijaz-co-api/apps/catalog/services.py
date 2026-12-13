from __future__ import annotations

from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.catalog.models import WHOLE_UNITS, Product
from apps.contracts.api_utils import page_queryset, record_change
from apps.contracts.errors import ApiError, ErrorCode
from apps.inventory.models import InventoryAdjustment, InventoryStock


def product_data(product: Product) -> dict[str, Any]:
    try:
        stock = product.stock
        stock_status = (
            "out_of_stock"
            if stock.quantity == 0
            else ("reorder" if stock.quantity <= stock.reorder_point else "in_stock")
        )
    except InventoryStock.DoesNotExist:
        stock_status = "out_of_stock"
    return {
        "productId": str(product.pk),
        "name": product.name,
        "description": product.description,
        "imageUrl": product.image_url,
        "quantity": f"{stock.quantity:.4f}" if stock_status != "out_of_stock" else "0.0000",
        "sku": product.sku,
        "barcode": product.barcode,
        "unit": product.unit,
        "prices": {
            "retail": f"{product.retail_price:.2f}",
            "wholesale": f"{product.wholesale_price:.2f}",
        },
        "stockStatus": stock_status,
    }


def list_products(query: dict[str, Any]) -> dict[str, Any]:
    products = Product.objects.select_related("stock").filter(is_active=True)
    if query.get("q"):
        products = products.filter(
            Q(name__icontains=query["q"])
            | Q(sku__icontains=query["q"])
            | Q(barcode__icontains=query["q"])
        )
    if query.get("unit"):
        products = products.filter(unit__iexact=query["unit"])
    rows, next_cursor = page_queryset(products, query)
    return {"items": [product_data(product) for product in rows], "nextCursor": next_cursor}


def get_product(product_id: object) -> dict[str, Any]:
    product = (
        Product.objects.select_related("stock")
        .filter(product_id=product_id, is_active=True)
        .first()
    )
    if not product:
        raise ApiError(ErrorCode.NOT_FOUND, "Product not found", 404)
    return {"product": product_data(product)}


def lookup_product_by_code(code: str) -> dict[str, Any]:
    matches = list(
        Product.objects.select_related("stock")
        .filter(is_active=True)
        .filter(Q(sku__iexact=code) | Q(barcode__iexact=code))[:2]
    )
    if not matches:
        raise ApiError(ErrorCode.NOT_FOUND, "No active product matches that code", 404)
    if len(matches) > 1:
        raise ApiError(ErrorCode.CONFLICT, "That code matches multiple products", 409)
    return {"product": product_data(matches[0])}


def create_product(payload: dict[str, Any], user: Any) -> dict[str, Any]:
    if payload["unit"].casefold() in WHOLE_UNITS:
        if payload["initialQuantity"] != payload["initialQuantity"].to_integral_value():
            raise ApiError(
                ErrorCode.VALIDATION_ERROR,
                "Unit-based products require whole opening quantities",
                422,
            )
    try:
        with transaction.atomic():
            product = Product.objects.create(
                name=payload["name"].strip(),
                description=payload.get("description", ""),
                image_url=payload.get("imageUrl", ""),
                sku=payload["sku"].strip(),
                barcode=(payload.get("barcode") or "").strip() or None,
                unit=payload["unit"].strip(),
                retail_price=payload["retailPrice"],
                wholesale_price=payload["wholesalePrice"],
            )
            stock = InventoryStock.objects.create(
                product=product,
                quantity=payload["initialQuantity"],
                reorder_point=payload["reorderPoint"],
            )
            if stock.quantity:
                InventoryAdjustment.objects.create(
                    product=product,
                    quantity=stock.quantity,
                    reason="Initial stock at product creation",
                    created_by=user,
                )
            record_change("product", product.pk, "created", product_data(product))
    except IntegrityError as exc:
        raise ApiError(ErrorCode.CONFLICT, "SKU or barcode already exists", 409) from exc
    return {
        "product": product_data(product),
        "inventory": {
            "productId": str(product.pk),
            "quantity": f"{stock.quantity:.4f}",
            "reorderPoint": f"{stock.reorder_point:.4f}",
        },
    }


def update_product(product_id: object, payload: dict[str, Any], user: Any) -> dict[str, Any]:
    try:
        with transaction.atomic():
            product = (
                Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
            )
            if not product:
                raise ApiError(ErrorCode.NOT_FOUND, "Product not found", 404)
            stock = InventoryStock.objects.select_for_update().get(product=product)
            if "quantity" in payload and stock.quantity != payload["expectedQuantity"]:
                raise ApiError(
                    ErrorCode.CONFLICT, "Stock changed. Reload the product before saving.", 409
                )
            fields = {
                "name": "name",
                "sku": "sku",
                "barcode": "barcode",
                "description": "description",
                "imageUrl": "image_url",
                "retailPrice": "retail_price",
                "wholesalePrice": "wholesale_price",
            }
            for key, field in fields.items():
                if key in payload:
                    setattr(
                        product, field, payload[key] or None if key == "barcode" else payload[key]
                    )
            product.save()
            if "quantity" in payload:
                quantity = payload["quantity"]
                if (
                    product.unit.casefold() in WHOLE_UNITS
                    and quantity != quantity.to_integral_value()
                ):
                    raise ApiError(
                        ErrorCode.VALIDATION_ERROR,
                        "Packaged products require whole quantities",
                        422,
                    )
                delta = quantity - stock.quantity
                if delta:
                    InventoryAdjustment.objects.create(
                        product=product, quantity=delta, reason=payload["reason"], created_by=user
                    )
                stock.quantity = quantity
            if "reorderPoint" in payload:
                stock.reorder_point = payload["reorderPoint"]
            stock.save()
            product.stock = stock
            data = product_data(product)
            record_change("product", product.pk, "updated", data)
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
            return {"product": data}
    except IntegrityError as exc:
        raise ApiError(ErrorCode.CONFLICT, "SKU or barcode already exists", 409) from exc


def delete_product(product_id: object) -> dict[str, Any]:
    with transaction.atomic():
        product = Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
        if not product:
            raise ApiError(ErrorCode.NOT_FOUND, "Product not found", 404)
        product.is_active = False
        product.save(update_fields=["is_active", "updated_at"])
        record_change("product", product.pk, "deleted", {"productId": str(product.pk)})
    return {"deleted": True}
