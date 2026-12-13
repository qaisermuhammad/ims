import uuid

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.authentication import services
from apps.authentication.serializers import (
    ContactUpdateSerializer,
    EmptyRequestSerializer,
    LoginRequestSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterRequestSerializer,
    VerificationCodeSerializer,
)
from apps.contracts.errors import ApiError, ErrorCode
from apps.contracts.throttles import AuthenticationRateThrottle
from apps.contracts.views.base import OperationAPIView


def browser_session(request, response):
    from time import time

    from django.contrib.auth import get_user_model, login
    from django.middleware.csrf import get_token

    if request.headers.get("X-Session-Mode") == "cookie":
        user = get_user_model().objects.get(pk=response.data["user"]["userId"])
        login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_version"] = user.token_version
        request.session["started_at"] = time()
        response.data.pop("accessToken", None)
        from django.conf import settings

        response.data["tokenType"] = "Session"
        response.data["expiresIn"] = settings.SESSION_COOKIE_AGE
        get_token(request._request)
    response["Cache-Control"] = "no-store"
    return response


def enforce_browser_csrf(request):
    from rest_framework.authentication import SessionAuthentication

    SessionAuthentication().enforce_csrf(request)


class CsrfTokenView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from django.middleware.csrf import get_token

        response = Response({"csrfToken": get_token(request._request)})
        response["Cache-Control"] = "no-store"
        return response


class LogoutView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        from django.contrib.auth import logout

        enforce_browser_csrf(request)
        logout(request._request)
        response = Response({"message": "Signed out"})
        response["Cache-Control"] = "no-store"
        return response


class RegisterView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthenticationRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        enforce_browser_csrf(request)
        return browser_session(
            request,
            self.body(request, RegisterRequestSerializer, services.register, status_code=201),
        )


class LoginView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthenticationRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        enforce_browser_csrf(request)
        return browser_session(request, self.body(request, LoginRequestSerializer, services.login))


class CurrentUserView(OperationAPIView):
    def get(self, request):
        try:
            user_id = uuid.UUID(str(request.user.pk))
        except (ValueError, TypeError, AttributeError) as exc:
            raise AuthenticationFailed("The authenticated user identifier is invalid") from exc
        response = services.get_current_user(user_id)
        if response is None:
            raise ApiError(ErrorCode.NOT_FOUND, "User not found", 404)
        return Response(response)


class ContactUpdateView(OperationAPIView):
    throttle_classes = [AuthenticationRateThrottle]
    throttle_scope = "contact_verification"

    def post(self, request):
        response = self.body(
            request,
            ContactUpdateSerializer,
            lambda payload: services.update_contacts(request.user, payload),
        )
        if request.session.get("auth_version") is not None:
            request.user.refresh_from_db()
            request.session.cycle_key()
            request.session["auth_version"] = request.user.token_version
        return response


class ContactVerificationView(OperationAPIView):
    throttle_classes = [AuthenticationRateThrottle]
    throttle_scope = "contact_verification"

    def post(self, request, purpose: str, action: str):
        if action == "request":
            return self.body(
                request,
                EmptyRequestSerializer,
                lambda _payload: services.request_contact_verification(request.user, purpose),
            )
        if action == "confirm":
            return self.body(
                request,
                VerificationCodeSerializer,
                lambda payload: services.confirm_contact_verification(
                    request.user, purpose, payload["code"]
                ),
            )
        raise ApiError(ErrorCode.NOT_FOUND, "Verification action not found", 404)


class PasswordResetView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthenticationRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request, action: str):
        if action == "request":
            return self.body(
                request, PasswordResetRequestSerializer, services.request_password_reset
            )
        if action == "confirm":
            return self.body(
                request,
                PasswordResetConfirmSerializer,
                services.confirm_password_reset,
            )
        raise ApiError(ErrorCode.NOT_FOUND, "Password reset action not found", 404)
