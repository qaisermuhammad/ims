from __future__ import annotations

import logging
import time
import uuid

logger = logging.getLogger("ijaz_co.requests")


class RequestLoggingMiddleware:
    def __init__(self, get_response: object) -> None:
        self.get_response = get_response

    def __call__(self, request: object) -> object:
        started = time.monotonic()
        candidate = request.headers.get("X-Request-ID", "")
        request_id = (
            candidate
            if len(candidate) <= 64 and candidate.replace("-", "").isalnum()
            else str(uuid.uuid4())
        )
        request.request_id = request_id
        try:
            response = self.get_response(request)
        except Exception:
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.path,
                    "duration_ms": round((time.monotonic() - started) * 1000, 2),
                },
            )
            raise
        response["X-Request-ID"] = request_id
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            },
        )
        return response


class RequestGuardMiddleware:
    """Early bounded-body and shared-counter guard. Not a volumetric DDoS defense."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from hashlib import sha256

        from django.conf import settings
        from django.core.cache import cache
        from django.http import JsonResponse

        def reject(message, status):
            response = JsonResponse(
                {
                    "error": {
                        "code": (
                            "RATE_LIMITED"
                            if status == 429
                            else "INTERNAL_ERROR"
                            if status == 503
                            else "BAD_REQUEST"
                        ),
                        "details": None,
                        "message": message,
                    }
                },
                status=status,
            )
            response["Cache-Control"] = "no-store"
            if status == 429:
                response["Retry-After"] = "60"
            return response

        if len(request.get_full_path()) > 4096:
            return reject("Request URL is too long", 414)
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            return reject("Invalid content length", 400)
        maximum = (
            settings.MAX_UPLOAD_BYTES
            if request.content_type == "multipart/form-data"
            else settings.MAX_JSON_REQUEST_BYTES
        )
        if length < 0 or length > maximum:
            return reject("Request body is too large", 413)
        if settings.REQUEST_GUARD_ENABLED:
            address = request.META.get("REMOTE_ADDR", "unknown")
            key = (
                "request-window:"
                + sha256(address.encode()).hexdigest()
                + ":"
                + str(int(time.time()) // 60)
            )
            try:
                if cache.add(key, 1, 65):
                    count = 1
                else:
                    count = cache.incr(key)
            except Exception:
                logger.exception("security_counter_unavailable")
                return reject("Service temporarily unavailable", 503)
            if count > settings.REQUESTS_PER_IP_MINUTE:
                return reject("Request limit exceeded. Retry later.", 429)
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response
