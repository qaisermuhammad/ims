from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Flat runtime configuration. Provider selection occurs in the composition root."""

    environment: str
    port: int
    database_url: str | None
    redis_url: str | None
    storage_account_url: str | None
    azurite_connection_string: str | None
    django_secret_key: str | None
    auth_private_key: str | None
    auth_public_key: str | None
    auth_issuer: str | None
    auth_audience: str | None
    max_upload_bytes: int
    retail_credit_limit: str
    wholesale_credit_limit: str
    jwt_access_token_seconds: int


def load_config(environ: Mapping[str, str] | None = None) -> AppConfig:
    values = os.environ if environ is None else environ
    raw_port = values.get("PORT", "8000")
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535")

    try:
        max_upload_bytes = int(values.get("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    except ValueError as exc:
        raise ValueError("MAX_UPLOAD_BYTES must be an integer") from exc
    if max_upload_bytes < 1:
        raise ValueError("MAX_UPLOAD_BYTES must be positive")
    try:
        jwt_access_token_seconds = int(values.get("JWT_ACCESS_TOKEN_SECONDS", "900"))
    except ValueError as exc:
        raise ValueError("JWT_ACCESS_TOKEN_SECONDS must be an integer") from exc
    if not 1 <= jwt_access_token_seconds <= 3600:
        raise ValueError("JWT_ACCESS_TOKEN_SECONDS must be between 1 and 3600")

    return AppConfig(
        environment=values.get("APP_ENV", "Production"),
        port=port,
        database_url=values.get("DATABASE_URL"),
        redis_url=values.get("REDIS_URL"),
        storage_account_url=values.get("AZURE_STORAGE_ACCOUNT_URL"),
        azurite_connection_string=values.get("AZURITE_CONNECTION_STRING"),
        django_secret_key=values.get("DJANGO_SECRET_KEY"),
        auth_private_key=values.get("AUTH_PRIVATE_KEY"),
        auth_public_key=values.get("AUTH_PUBLIC_KEY"),
        auth_issuer=values.get("AUTH_ISSUER"),
        auth_audience=values.get("AUTH_AUDIENCE"),
        max_upload_bytes=max_upload_bytes,
        retail_credit_limit=values.get("CREDIT_RETAIL_LIMIT", "50000.00"),
        wholesale_credit_limit=values.get("CREDIT_WHOLESALE_LIMIT", "500000.00"),
        jwt_access_token_seconds=jwt_access_token_seconds,
    )
