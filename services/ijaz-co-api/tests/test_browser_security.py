import time
from unittest.mock import patch

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
PASSWORD = "Strong-Password-2026!"


@pytest.fixture(autouse=True)
def clear_counters():
    cache.clear()


@pytest.fixture
def user():
    return get_user_model().objects.create_user(
        phone="+923001234567",
        email="browser@example.test",
        name="Browser User",
        password=PASSWORD,
        roles=["customer"],
    )


def login(client, user):
    bootstrap = client.get("/api/auth/csrf")
    assert bootstrap.status_code == 200
    response = client.post(
        "/api/auth/login",
        {"email": user.email, "password": PASSWORD},
        format="json",
        HTTP_X_SESSION_MODE="cookie",
        HTTP_X_CSRFTOKEN=bootstrap.data["csrfToken"],
    )
    assert response.status_code == 200
    return response


def test_browser_login_requires_csrf_and_rejects_foreign_origin(user):
    client = APIClient(enforce_csrf_checks=True)
    assert (
        client.post(
            "/api/auth/login", {"email": user.email, "password": PASSWORD}, format="json"
        ).status_code
        == 403
    )
    token = client.get("/api/auth/csrf").data["csrfToken"]
    response = client.post(
        "/api/auth/login",
        {"email": user.email, "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=token,
        HTTP_ORIGIN="https://attacker.example",
    )
    assert response.status_code == 403


def test_cookie_session_survives_new_client_and_logout_prevents_replay(user):
    client = APIClient(enforce_csrf_checks=True)
    response = login(client, user)
    assert "accessToken" not in response.data
    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"] and cookie["samesite"] == "Strict"
    assert not cookie["expires"]  # browser-session cookie
    saved = cookie.value
    reloaded = APIClient(enforce_csrf_checks=True)
    reloaded.cookies = client.cookies.copy()
    assert reloaded.get("/api/auth/me").status_code == 200
    assert reloaded.post("/api/auth/logout", {}, format="json").status_code == 403
    token = reloaded.cookies[settings.CSRF_COOKIE_NAME].value
    assert (
        reloaded.post("/api/auth/logout", {}, format="json", HTTP_X_CSRFTOKEN=token).status_code
        == 200
    )
    replay = APIClient()
    replay.cookies[settings.SESSION_COOKIE_NAME] = saved
    assert replay.get("/api/auth/me").status_code == 401
    assert not Session.objects.filter(session_key=saved).exists()


@pytest.mark.parametrize("reason", ["absolute", "idle", "revoked", "disabled"])
def test_expired_or_revoked_sessions_cannot_access_data(user, reason):
    client = APIClient(enforce_csrf_checks=True)
    login(client, user)
    if reason == "absolute":
        session = client.session
        session["started_at"] = time.time() - settings.BROWSER_SESSION_MAX_SECONDS - 1
        session.save()
    elif reason == "idle":
        from django.utils import timezone

        Session.objects.filter(session_key=client.session.session_key).update(
            expire_date=timezone.now()
        )
    elif reason == "revoked":
        user.token_version += 1
        user.save(update_fields=["token_version"])
    else:
        user.is_active = False
        user.save(update_fields=["is_active"])
    assert client.get("/api/auth/me").status_code == 401


def test_request_bounds_and_shared_limit_ignore_forged_forwarding(settings):
    settings.REQUEST_GUARD_ENABLED = True
    settings.REQUESTS_PER_IP_MINUTE = 2
    client = APIClient()
    assert client.get("/api/auth/csrf", HTTP_X_FORWARDED_FOR="1.1.1.1").status_code == 200
    assert client.get("/api/auth/csrf", HTTP_X_FORWARDED_FOR="2.2.2.2").status_code == 200
    blocked = client.get("/api/auth/csrf", HTTP_X_FORWARDED_FOR="3.3.3.3")
    assert blocked.status_code == 429 and blocked["Retry-After"] == "60"
    assert (
        client.generic(
            "POST",
            "/api/auth/login",
            b"x",
            content_type="application/json",
            CONTENT_LENGTH=str(settings.MAX_JSON_REQUEST_BYTES + 1),
        ).status_code
        == 413
    )
    assert client.get("/api/auth/csrf?" + "x" * 4100).status_code == 414


def test_counter_failure_fails_closed(settings):
    settings.REQUEST_GUARD_ENABLED = True
    with patch("django.core.cache.cache.add", side_effect=ConnectionError("offline")):
        assert APIClient().get("/api/auth/csrf").status_code == 503


def test_sql_injection_does_not_authenticate_or_change_users(user):
    client = APIClient()
    before = get_user_model().objects.count()
    response = client.post(
        "/api/auth/login",
        {"email": "' OR 1=1; DROP TABLE users; --", "password": PASSWORD},
        format="json",
    )
    assert response.status_code in (400, 401, 422)
    assert get_user_model().objects.count() == before
    assert get_user_model().objects.get(pk=user.pk).check_password(PASSWORD)


def test_contact_change_requires_password_and_revokes_other_browser(user):
    first = APIClient(enforce_csrf_checks=True)
    second = APIClient(enforce_csrf_checks=True)
    login(first, user)
    login(second, user)
    token = first.cookies[settings.CSRF_COOKIE_NAME].value
    payload = {
        "name": user.name,
        "email": "changed@example.test",
        "phone": user.phone,
        "phoneCountry": "PK",
    }
    assert (
        first.post("/api/auth/contacts", payload, format="json", HTTP_X_CSRFTOKEN=token).status_code
        == 403
    )
    payload["currentPassword"] = PASSWORD
    assert (
        first.post("/api/auth/contacts", payload, format="json", HTTP_X_CSRFTOKEN=token).status_code
        == 200
    )
    assert first.get("/api/auth/me").status_code == 200
    assert second.get("/api/auth/me").status_code == 401


def test_catalog_search_treats_sql_as_literal_data():
    from apps.catalog.models import Product
    from apps.catalog.services import list_products

    payload = "' OR 1=1; DROP TABLE catalog_products; --"
    Product.objects.create(
        name=payload, sku="SQL-LITERAL", unit="each", retail_price=1, wholesale_price=1
    )
    Product.objects.create(
        name="Unrelated product", sku="SAFE", unit="each", retail_price=1, wholesale_price=1
    )
    result = list_products({"q": payload})
    assert [row["sku"] for row in result["items"]] == ["SQL-LITERAL"]
    assert Product.objects.count() == 2
