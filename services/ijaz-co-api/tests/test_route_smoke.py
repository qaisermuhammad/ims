import traceback
import uuid
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser
from apps.credit.services import get_sync_changes

pytestmark = pytest.mark.django_db


def test_every_registered_api_route_returns_a_handled_response(caplog) -> None:
    assert get_sync_changes("0")["nextCursor"] == "0"
    staff = ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone="+923001234567",
        password="a-very-long-test-password",
        name="Smoke Staff",
        roles=["staff"],
        is_staff=True,
    )
    client = APIClient()
    client.force_authenticate(staff)
    resource_id = uuid.uuid4()
    probes = [
        ("get", "/api/health", None),
        ("get", "/api/products", None),
        ("get", "/api/products/lookup?code=SKU-001", None),
        ("post", "/api/products", {}),
        ("get", f"/api/products/{resource_id}", None),
        ("get", "/api/inventory", None),
        ("patch", f"/api/inventory/{resource_id}", {}),
        ("get", "/api/customers", None),
        ("post", "/api/customers", {}),
        ("post", f"/api/customers/{resource_id}/wholesale-review", {}),
        ("post", "/api/uploads", {}),
        ("post", "/api/orders", {}),
        ("get", f"/api/orders/{resource_id}", None),
        ("post", "/api/pos/sales", {}),
        ("get", "/api/pos/sales/recent", None),
        ("get", "/api/credit/accounts", None),
        ("get", "/api/credit/payments", None),
        ("post", f"/api/credit/accounts/{resource_id}/payments", {}),
        ("post", "/api/credit/limit-requests", {}),
        ("get", "/api/credit/recovery-exports", None),
        ("get", "/api/suppliers", None),
        ("post", "/api/suppliers", {}),
        ("get", f"/api/suppliers/{resource_id}/ledger", None),
        ("post", f"/api/suppliers/{resource_id}/purchases", {}),
        ("post", f"/api/suppliers/{resource_id}/payments", {}),
        ("post", "/api/sync/operations", {}),
        ("get", "/api/sync/changes?cursor=0", None),
        ("post", "/api/auth/register", {}),
        ("post", "/api/auth/login", {}),
        ("get", "/api/auth/me", None),
        ("get", "/api/admin/users", None),
        ("post", "/api/admin/users", {}),
        ("patch", f"/api/admin/users/{resource_id}", {}),
        ("delete", f"/api/admin/users/{resource_id}", None),
        ("get", "/api/openapi.json", None),
        ("get", "/api/docs", None),
    ]

    with patch("apps.contracts.views.health.get_services") as mocked_services:
        mocked_services.return_value.storage.health_check.return_value = True
        mocked_services.return_value.cache.health_check.return_value = True
        for method, path, body in probes:
            response = (
                getattr(client, method)(path, body, format="json")
                if body is not None
                else getattr(client, method)(path)
            )
            if response.status_code >= 500:
                traces = "\n".join(
                    "".join(traceback.format_exception(*record.exc_info))
                    for record in caplog.records
                    if record.exc_info
                )
                caplog.clear()
                pytest.fail(
                    f"{method.upper()} {path} returned {response.status_code}: "
                    f"{response.data}\n{traces.splitlines()[-1:]}"
                )
