from rest_framework.permissions import BasePermission

ROLE_CHOICES = ("owner", "cashier", "inventory", "procurement", "accountant", "customer")
LEGACY_ROLE_MAP = {"staff": "cashier"}


def user_role(user) -> str | None:
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return "owner"
    roles = {LEGACY_ROLE_MAP.get(role, role) for role in (getattr(user, "roles", []) or [])}
    roles.discard("owner")
    return next((role for role in ROLE_CHOICES if role in roles), None)


def has_role(user, allowed_roles: tuple[str, ...] | set[str]) -> bool:
    role = user_role(user)
    return role == "owner" or role in allowed_roles


class RoleRequired(BasePermission):
    def has_permission(self, request, view) -> bool:
        return has_role(request.user, getattr(view, "required_roles", ()))


class OwnerOnly(BasePermission):
    def has_permission(self, request, view) -> bool:
        return user_role(request.user) == "owner"


class StaffOnly(BasePermission):
    """Compatibility permission for routes that should be available to any employee."""

    def has_permission(self, request, view) -> bool:
        return has_role(
            request.user,
            ("cashier", "inventory", "procurement", "accountant"),
        )
