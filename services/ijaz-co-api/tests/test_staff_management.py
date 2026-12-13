import uuid

import pytest
from rest_framework.test import APIClient

from apps.authentication.models import ApplicationUser

pytestmark = pytest.mark.django_db


def make_user(role: str, *, owner: bool = False) -> ApplicationUser:
    return ApplicationUser.objects.create_user(
        email=f"user-{uuid.uuid4().hex}@example.test",
        phone=f"+92300{uuid.uuid4().int % 10**7:07d}",
        password="a-strong-test-password",
        name=f"{role.title()} User",
        roles=["admin"] if owner else [role],
        is_staff=True,
        is_superuser=owner,
    )


def authenticated(user: ApplicationUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_owner_can_provision_change_and_deactivate_staff() -> None:
    client = authenticated(make_user("owner", owner=True))
    created = client.post(
        "/api/admin/users",
        {
            "name": "Counter Operator",
            "phone": "+923001234567",
            "phoneCountry": "PK",
            "email": "counter@example.test",
            "password": "Strong-Staff-Password-2026!",
            "role": "cashier",
        },
        format="json",
    )
    assert created.status_code == 201
    staff_id = created.data["user"]["userId"]
    staff = ApplicationUser.objects.get(pk=staff_id)
    assert staff.roles == ["cashier"]
    assert staff.is_staff is False
    assert staff.is_superuser is False

    updated = client.patch(
        f"/api/admin/users/{staff_id}",
        {
            "role": "accountant",
            "name": "Accounts Operator",
            "adminPassword": "a-strong-test-password",
        },
        format="json",
    )
    assert updated.status_code == 200
    assert updated.data["user"]["role"] == "accountant"

    deactivated = client.patch(
        f"/api/admin/users/{staff_id}",
        {"isActive": False, "adminPassword": "a-strong-test-password"},
        format="json",
    )
    assert deactivated.status_code == 200
    assert deactivated.data["user"]["isActive"] is False
    assert ApplicationUser.objects.get(pk=staff_id).is_active is False


def test_only_owner_can_manage_staff_and_owner_role_cannot_be_assigned() -> None:
    cashier = authenticated(make_user("cashier"))

    assert cashier.get("/api/admin/users").status_code == 403
    assert (
        cashier.post(
            "/api/admin/users",
            {
                "name": "Attempted Owner",
                "phone": "+923001234568",
                "phoneCountry": "PK",
                "email": "attempt@example.test",
                "password": "Strong-Staff-Password-2026!",
                "role": "owner",
            },
            format="json",
        ).status_code
        == 403
    )

    owner_client = authenticated(make_user("owner", owner=True))
    invalid_role = owner_client.post(
        "/api/admin/users",
        {
            "name": "Attempted Owner",
            "phone": "+923001234568",
            "phoneCountry": "PK",
            "email": "attempt@example.test",
            "password": "Strong-Staff-Password-2026!",
            "role": "owner",
        },
        format="json",
    )
    assert invalid_role.status_code == 422


def test_employees_cannot_deactivate_themselves_or_edit_owner_accounts() -> None:
    owner = make_user("owner", owner=True)
    owner_client = authenticated(owner)
    employee = make_user("cashier")
    employee_client = authenticated(employee)

    self_deactivate = employee_client.patch(
        f"/api/admin/users/{employee.pk}", {"isActive": False}, format="json"
    )
    edit_owner = owner_client.patch(
        f"/api/admin/users/{owner.pk}", {"name": "Changed"}, format="json"
    )

    assert self_deactivate.status_code == 403
    assert edit_owner.status_code == 200


def test_all_user_groups_are_listed_and_secrets_are_excluded():
    owner = make_user("owner", owner=True)
    customer = make_user("customer")
    employee = make_user("cashier")
    response = authenticated(owner).get("/api/admin/users")
    assert {row["userId"] for row in response.data["items"]} == {
        str(owner.pk),
        str(customer.pk),
        str(employee.pk),
    }
    assert {row["role"] for row in response.data["items"]} == {"owner", "customer", "cashier"}
    assert all(
        "password" not in row and "token_version" not in row for row in response.data["items"]
    )


def test_contact_edit_requires_reauthentication_resets_verification_and_revokes_token():
    from datetime import timedelta

    from django.utils import timezone

    from apps.authentication.jwt_auth import issue_access_token
    from apps.authentication.models import ContactVerificationChallenge, UserAdministrationAudit
    from apps.customers.models import Customer

    owner = make_user("owner", owner=True)
    target = make_user("customer")
    target.email_verified = target.phone_verified = True
    target.save(update_fields=["email_verified", "phone_verified"])
    profile = Customer.objects.create(
        user=target, name=target.name, email=target.email, phone=target.phone
    )
    challenge = ContactVerificationChallenge.objects.create(
        user=target,
        purpose="email",
        code_hash="old",
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    token, _ = issue_access_token(target)
    client = authenticated(owner)
    url = f"/api/admin/users/{target.pk}"
    payload = {
        "name": "Corrected name",
        "email": "corrected@example.test",
        "phone": "+923451234567",
        "phoneCountry": "PK",
        "reason": "Correct customer contact",
    }
    assert client.patch(url, payload, format="json").status_code == 403
    target.refresh_from_db()
    assert target.email_verified is True
    response = client.patch(
        url, {**payload, "adminPassword": "a-strong-test-password"}, format="json"
    )
    assert response.status_code == 200
    target.refresh_from_db()
    profile.refresh_from_db()
    challenge.refresh_from_db()
    assert not target.email_verified and not target.phone_verified
    assert target.token_version == 1 and challenge.consumed_at is not None
    assert (
        profile.name == target.name
        and profile.email == target.email
        and profile.phone == target.phone
    )
    audit = UserAdministrationAudit.objects.get(target=target)
    assert audit.actor_id == owner.pk and "email" in audit.changed_fields
    assert "adminPassword" not in audit.changed_fields
    old_session = APIClient()
    old_session.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert old_session.get("/api/auth/me").status_code == 401


def test_duplicate_contacts_roll_back_and_owner_privilege_cannot_be_assigned():
    owner = make_user("owner", owner=True)
    target = make_user("cashier")
    client = authenticated(owner)
    url = f"/api/admin/users/{target.pk}"
    assert (
        client.patch(
            url,
            {
                "email": owner.email,
                "name": "Should roll back",
                "adminPassword": "a-strong-test-password",
            },
            format="json",
        ).status_code
        == 409
    )
    target.refresh_from_db()
    assert target.name == "Cashier User" and target.token_version == 0
    for field in [
        {"role": "owner"},
        {"is_superuser": True},
        {"password": "replacement-password"},
        {"emailVerified": True},
    ]:
        assert client.patch(url, field, format="json").status_code == 422


def test_self_deactivation_and_last_active_owner_are_protected():
    owner = make_user("owner", owner=True)
    inactive = make_user("owner", owner=True)
    inactive.is_active = False
    inactive.save(update_fields=["is_active"])
    payload = {"isActive": False, "adminPassword": "a-strong-test-password"}
    assert (
        authenticated(owner)
        .patch(f"/api/admin/users/{owner.pk}", payload, format="json")
        .status_code
        == 409
    )
    # Direct service call also guards the last active owner regardless of the caller.
    from apps.authentication.admin_services import update_staff_user
    from apps.contracts.errors import ApiError

    with pytest.raises(ApiError) as error:
        update_staff_user(owner.pk, payload, inactive)
    assert error.value.http_status == 409


@pytest.mark.parametrize("role", ["cashier", "inventory", "procurement", "accountant", "customer"])
def test_non_owners_cannot_edit_user_data(role):
    target = make_user("customer")
    client = authenticated(make_user(role))
    assert (
        client.patch(
            f"/api/admin/users/{target.pk}", {"name": "Unauthorized"}, format="json"
        ).status_code
        == 403
    )


@pytest.mark.parametrize("role", ["cashier", "inventory", "procurement", "accountant"])
def test_existing_customer_can_be_assigned_an_operational_role(role):
    from apps.authentication.jwt_auth import issue_access_token
    from apps.credit.models import CreditAccount
    from apps.customers.models import Customer

    owner = make_user("owner", owner=True)
    target = make_user("customer")
    profile = Customer.objects.create(
        user=target, name=target.name, email=target.email, phone=target.phone
    )
    credit = CreditAccount.objects.create(customer=profile, credit_limit="5000.00", balance="25.00")
    old_token, _ = issue_access_token(target)
    response = authenticated(owner).patch(
        f"/api/admin/users/{target.pk}",
        {
            "role": role,
            "adminPassword": "a-strong-test-password",
            "reason": "Assign employee duties",
        },
        format="json",
    )
    assert response.status_code == 200
    target.refresh_from_db()
    credit.refresh_from_db()
    assert target.roles == [role] and not target.is_staff and not target.is_superuser
    assert Customer.objects.get(user=target).pk == profile.pk and credit.balance == 25
    assert target.token_version == 1
    stale = APIClient()
    stale.credentials(HTTP_AUTHORIZATION=f"Bearer {old_token}")
    assert stale.get("/api/auth/me").status_code == 401
    token, _ = issue_access_token(target)
    current = APIClient()
    current.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert current.post("/api/pos/sales", {}, format="json").status_code == (
        422 if role == "cashier" else 403
    )
    assert current.patch(f"/api/inventory/{uuid.uuid4()}", {}, format="json").status_code == (
        422 if role == "inventory" else 403
    )
    assert current.post("/api/suppliers", {}, format="json").status_code == (
        422 if role == "procurement" else 403
    )
    assert current.get("/api/credit/accounts").status_code == (200 if role == "accountant" else 403)
    assert current.get("/api/admin/users").status_code == 403


def test_returning_employee_to_customer_creates_profile_and_removes_staff_access():
    from apps.credit.models import CreditAccount
    from apps.customers.models import Customer

    owner = make_user("owner", owner=True)
    target = make_user("accountant")
    response = authenticated(owner).patch(
        f"/api/admin/users/{target.pk}",
        {"role": "customer", "adminPassword": "a-strong-test-password"},
        format="json",
    )
    assert response.status_code == 200
    target.refresh_from_db()
    assert target.roles == ["customer"] and not target.is_staff
    assert CreditAccount.objects.filter(customer=Customer.objects.get(user=target)).exists()
    assert authenticated(target).get("/api/credit/accounts").status_code == 403


def test_role_changes_require_reauthentication_and_cannot_demote_super_admin():
    owner = make_user("owner", owner=True)
    target = make_user("customer")
    client = authenticated(owner)
    assert (
        client.patch(
            f"/api/admin/users/{target.pk}", {"role": "cashier"}, format="json"
        ).status_code
        == 403
    )
    target.refresh_from_db()
    assert target.roles == ["customer"]
    assert (
        client.patch(
            f"/api/admin/users/{owner.pk}",
            {"role": "cashier", "adminPassword": "a-strong-test-password"},
            format="json",
        ).status_code
        == 403
    )


def test_self_service_contact_change_invalidates_existing_codes_and_syncs_profile():
    from datetime import timedelta

    from django.utils import timezone

    from apps.authentication.models import ContactVerificationChallenge
    from apps.authentication.services import update_contacts
    from apps.customers.models import Customer

    target = make_user("customer")
    profile = Customer.objects.create(
        user=target, name=target.name, email=target.email, phone=target.phone
    )
    code = ContactVerificationChallenge.objects.create(
        user=target,
        purpose="email",
        code_hash="old",
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    update_contacts(
        target,
        {
            "name": "Corrected",
            "email": "updated@example.test",
            "currentPassword": "a-strong-test-password",
            "phone": target.phone,
            "phoneCountry": "PK",
        },
    )
    code.refresh_from_db()
    profile.refresh_from_db()
    assert code.consumed_at is not None
    assert profile.name == "Corrected" and profile.email == "updated@example.test"


@pytest.mark.parametrize("duplicate_fields", [("email",), ("phone",), ("email", "phone")])
def test_staff_duplicate_contacts_identify_each_field(duplicate_fields) -> None:
    client = authenticated(make_user("owner", owner=True))
    existing = make_user("cashier")
    payload = {
        "name": "New Employee", "email": "new-employee@example.test",
        "phone": "+923221234567", "phoneCountry": "PK",
        "password": "Strong-Staff-Password-2026!", "role": "inventory",
    }
    for field in duplicate_fields:
        payload[field] = getattr(existing, field)
    if "email" in duplicate_fields:
        payload["email"] = payload["email"].upper()
    before = ApplicationUser.objects.count()
    response = client.post("/api/admin/users", payload, format="json")
    assert response.status_code == 409
    assert set(response.data["error"]["details"]) == set(duplicate_fields)
    for messages in response.data["error"]["details"].values():
        assert "already registered" in messages[0]
    assert ApplicationUser.objects.count() == before


@pytest.mark.parametrize("changes,field", [
    ({"email": "wrong-email"}, "email"),
    ({"phone": "00000000"}, "phone"),
    ({"name": "   "}, "name"),
    ({"password": "12345678"}, "password"),
    ({"password": "short"}, "password"),
    ({"role": "owner"}, "role"),
])
def test_staff_invalid_details_return_field_errors(changes, field) -> None:
    client = authenticated(make_user("owner", owner=True))
    payload = {
        "name": "New Employee", "email": "new-employee@example.test",
        "phone": "+923221234567", "phoneCountry": "PK",
        "password": "Strong-Staff-Password-2026!", "role": "cashier",
        **changes,
    }
    before = ApplicationUser.objects.count()
    response = client.post("/api/admin/users", payload, format="json")
    assert response.status_code == 422
    assert response.data["error"]["details"][field]
    assert ApplicationUser.objects.count() == before


def test_staff_missing_details_return_all_required_fields() -> None:
    client = authenticated(make_user("owner", owner=True))
    response = client.post("/api/admin/users", {}, format="json")
    assert response.status_code == 422
    assert set(response.data["error"]["details"]) == {
        "name", "email", "phone", "phoneCountry", "password", "role",
    }
