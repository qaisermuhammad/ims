import os
import secrets

os.environ.setdefault("APP_ENV", "Testing")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("AUTH_ISSUER", "ijaz-co-test")
os.environ.setdefault("AUTH_AUDIENCE", "ijaz-co-test-client")


def pytest_collection_modifyitems(items):
    """Attach orthogonal scope/technique markers without duplicating test cases."""
    import pytest

    unit_files = {"test_operation_validators.py", "test_request_serializers.py"}
    security_files = {
        "test_browser_security.py", "test_authentication.py", "test_role_permissions.py",
        "test_staff_management.py", "test_user_requirements.py",
    }
    for item in items:
        name = item.path.name
        item.add_marker(pytest.mark.regression)
        if name in unit_files:
            item.add_marker(pytest.mark.unit)
            item.add_marker(pytest.mark.whitebox)
        else:
            item.add_marker(pytest.mark.integration)
            item.add_marker(pytest.mark.graybox)
        if name in security_files:
            item.add_marker(pytest.mark.security)
        if name == "test_route_smoke.py":
            item.add_marker(pytest.mark.smoke)
