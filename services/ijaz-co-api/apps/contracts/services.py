from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

JsonObject = Mapping[str, object]


class AuthenticatedUser(Protocol):
    user_id: UUID
    name: str
    phone: str
    roles: Sequence[str]


class AuthenticationService(Protocol):
    def register(self, payload: JsonObject) -> JsonObject: ...

    def login(self, payload: JsonObject) -> JsonObject: ...

    def authenticate(self, authorization: str | None) -> AuthenticatedUser | None: ...

    def get_current_user(self, user_id: UUID) -> JsonObject | None: ...


class CatalogService(Protocol):
    def list_products(self, query: JsonObject) -> JsonObject: ...

    def get_product(self, product_id: UUID) -> JsonObject | None: ...


class InventoryService(Protocol):
    def list_inventory(self, query: JsonObject) -> JsonObject: ...

    def adjust_inventory(self, product_id: UUID, payload: JsonObject) -> JsonObject: ...


class CustomerService(Protocol):
    def create_customer(self, payload: JsonObject) -> JsonObject: ...

    def submit_wholesale_review(
        self,
        customer_id: UUID,
        payload: JsonObject,
    ) -> JsonObject: ...


class EvidenceStorageService(Protocol):
    def store_evidence(
        self,
        purpose: str,
        file_name: str,
        content_type: str,
        content: bytes,
    ) -> UUID: ...


class OrderService(Protocol):
    def create_order(self, payload: JsonObject) -> JsonObject: ...

    def get_order(self, order_id: UUID) -> JsonObject | None: ...


class PosService(Protocol):
    def create_sale(self, payload: JsonObject) -> JsonObject: ...


class CreditService(Protocol):
    def list_accounts(self, query: JsonObject) -> JsonObject: ...

    def record_payment(self, account_id: UUID, payload: JsonObject) -> JsonObject: ...

    def request_limit(self, payload: JsonObject) -> JsonObject: ...

    def list_recovery_exports(self, query: JsonObject) -> JsonObject: ...


class SyncService(Protocol):
    def submit_operations(self, payload: JsonObject) -> JsonObject: ...

    def get_changes(self, cursor: str) -> JsonObject: ...


class HealthService(Protocol):
    def check(self) -> tuple[JsonObject, bool]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
