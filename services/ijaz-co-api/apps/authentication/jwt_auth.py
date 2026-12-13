from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


def issue_access_token(user: Any) -> tuple[str, int]:
    lifetime = settings.JWT_ACCESS_TOKEN_SECONDS
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(user.pk),
            "ver": user.token_version,
            "iss": settings.AUTH_ISSUER,
            "aud": settings.AUTH_AUDIENCE,
            "iat": now,
            "exp": now + timedelta(seconds=lifetime),
            "jti": str(uuid.uuid4()),
        },
        settings.AUTH_PRIVATE_KEY,
        algorithm="RS256",
    )
    return token, lifetime


class JWTAuthentication(BaseAuthentication):
    def authenticate(self, request: object) -> tuple[Any, None] | None:
        header = request.headers.get("Authorization", "")
        if not header:
            return None
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise AuthenticationFailed("A bearer access token is required")
        try:
            claims = jwt.decode(
                token,
                settings.AUTH_PUBLIC_KEY,
                algorithms=["RS256"],
                issuer=settings.AUTH_ISSUER,
                audience=settings.AUTH_AUDIENCE,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
            user_id = uuid.UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError, TypeError, KeyError) as exc:
            raise AuthenticationFailed("The access token is invalid or expired") from exc
        user_model = get_user_model()
        try:
            user = user_model.objects.get(pk=user_id, is_active=True)
        except user_model.DoesNotExist as exc:
            raise AuthenticationFailed("The access token user is unavailable") from exc
        if claims.get("ver", 0) != user.token_version:
            raise AuthenticationFailed("This session was revoked. Sign in again.")
        return user, None

    def authenticate_header(self, request: object) -> str:
        return "Bearer"


class CookieSessionAuthentication(BaseAuthentication):
    """Server-side browser sessions; bearer clients remain supported separately."""

    def authenticate(self, request):
        from time import time

        from django.contrib.auth import logout
        from rest_framework.authentication import SessionAuthentication

        user = getattr(request._request, "user", None)
        if not user or not user.is_authenticated:
            return None
        session = request._request.session
        if (
            session.get("auth_version") != user.token_version
            or time() - session.get("started_at", 0) > settings.BROWSER_SESSION_MAX_SECONDS
        ):
            logout(request._request)
            raise AuthenticationFailed("Session expired. Sign in again.")
        SessionAuthentication().enforce_csrf(request)
        return user, None

    def authenticate_header(self, request):
        return "Session"
