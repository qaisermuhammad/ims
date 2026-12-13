from __future__ import annotations

from typing import Protocol

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings
from django.conf import settings
from redis import Redis

AZURITE_STORAGE_API_VERSION = "2025-11-05"


class BlobClientProvider(Protocol):
    def get_client(self) -> BlobServiceClient: ...


class AzuriteBlobClientProvider:
    def __init__(self, connection_string: str) -> None:
        if not connection_string:
            raise RuntimeError("AZURITE_CONNECTION_STRING is required in Development")
        self.connection_string = connection_string
        self._client: BlobServiceClient | None = None

    def get_client(self) -> BlobServiceClient:
        if self._client is None:
            self._client = BlobServiceClient.from_connection_string(
                self.connection_string,
                api_version=AZURITE_STORAGE_API_VERSION,
            )
        return self._client


class ManagedIdentityBlobClientProvider:
    def __init__(self, account_url: str) -> None:
        if not account_url.startswith("https://"):
            raise RuntimeError("AZURE_STORAGE_ACCOUNT_URL must use HTTPS")
        self.account_url = account_url
        self._client: BlobServiceClient | None = None

    def get_client(self) -> BlobServiceClient:
        if self._client is None:
            self._client = BlobServiceClient(
                account_url=self.account_url,
                credential=DefaultAzureCredential(),
            )
        return self._client


def create_blob_client_provider(
    app_environment: str,
    azurite_connection_string: str | None,
    account_url: str | None,
) -> BlobClientProvider:
    if app_environment == "Development":
        return AzuriteBlobClientProvider(azurite_connection_string or "")
    if not account_url or not account_url.startswith("https://"):
        raise RuntimeError("AZURE_STORAGE_ACCOUNT_URL must be configured with HTTPS")
    return ManagedIdentityBlobClientProvider(account_url)


class BlobStorageService:
    def __init__(self, provider: BlobClientProvider) -> None:
        self.provider = provider

    def store(self, container: str, name: str, content: bytes, content_type: str) -> str:
        client = self.provider.get_client()
        container_client = client.get_container_client(container)
        try:
            container_client.create_container()
        except Exception as exc:
            if getattr(exc, "status_code", None) != 409:
                raise
        blob_client = container_client.get_blob_client(name)
        blob_client.upload_blob(
            content,
            overwrite=False,
            content_settings=ContentSettings(content_type=content_type),
        )
        return blob_client.url

    def health_check(self) -> bool:
        try:
            self.provider.get_client().get_account_information()
            return True
        except Exception:
            return False


class ResilientRedisCache:
    """Best-effort cache; failures never replace PostgreSQL as the correctness boundary."""

    def __init__(self, redis_url: str | None) -> None:
        self._client: Redis | None = None
        self._available = False
        if redis_url:
            try:
                self._client = Redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1)
                self._available = True
            except Exception:
                self._client = None

    def get(self, key: str) -> bytes | None:
        try:
            return self._client.get(key) if self._available and self._client else None
        except Exception:
            return None

    def set(self, key: str, value: bytes, ttl_seconds: int = 60) -> None:
        try:
            if self._available and self._client:
                self._client.setex(key, ttl_seconds, value)
        except Exception:
            self._available = False

    def health_check(self) -> bool:
        try:
            return bool(self._available and self._client and self._client.ping())
        except Exception:
            self._available = False
            return False


def create_storage_service() -> BlobStorageService:
    provider = create_blob_client_provider(
        settings.APP_ENV,
        settings.AZURITE_CONNECTION_STRING,
        settings.AZURE_STORAGE_ACCOUNT_URL,
    )
    return BlobStorageService(provider)
