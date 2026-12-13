from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.contracts.registry import get_services
from apps.contracts.views.base import OperationAPIView


class HealthView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        services = get_services()
        try:
            connection.ensure_connection()
            database_ok = True
        except Exception:
            database_ok = False
        storage_ok = services.storage.health_check()
        cache_ok = services.cache.health_check()
        checks = {
            "database": "healthy" if database_ok else "unhealthy",
            "storage": "healthy" if storage_ok else "unhealthy",
            "redis": "healthy" if cache_ok else "degraded",
        }
        status = "unhealthy" if not database_ok else (
            "healthy" if storage_ok and cache_ok else "degraded"
        )
        return Response(
            {"status": status, "services": checks},
            status=503 if not database_ok else 200,
        )
