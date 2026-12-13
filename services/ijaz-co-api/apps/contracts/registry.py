from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from apps.contracts.providers import BlobStorageService, ResilientRedisCache, create_storage_service


@dataclass(frozen=True, slots=True)
class ServiceRegistry:
    storage: BlobStorageService
    cache: ResilientRedisCache


_services: ServiceRegistry | None = None


def initialize_services() -> ServiceRegistry:
    global _services
    if _services is None:
        _services = ServiceRegistry(
            storage=create_storage_service(),
            cache=ResilientRedisCache(settings.REDIS_URL),
        )
    return _services


def get_services() -> ServiceRegistry:
    return _services or initialize_services()
