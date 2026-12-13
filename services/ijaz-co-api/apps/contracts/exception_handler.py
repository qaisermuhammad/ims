from __future__ import annotations

import logging
import math

from django.db import IntegrityError
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.contracts.errors import ApiError, ErrorCode

logger = logging.getLogger("ijaz_co.api")


def api_exception_handler(exc: Exception, context: dict[str, object]) -> Response | None:
    if isinstance(exc, ApiError):
        body = {
            "error": {
                "code": exc.code.value,
                "message": str(exc),
                "details": exc.details,
            }
        }
        if exc.http_status >= 500:
            logger.error("api_error", extra={"code": exc.code.value})
        else:
            logger.info("api_error", extra={"code": exc.code.value})
        return Response(body, status=exc.http_status)

    if isinstance(exc, IntegrityError):
        return api_exception_handler(
            ApiError(ErrorCode.CONFLICT, "The request conflicts with existing data", 409),
            context,
        )

    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, exceptions.ValidationError):
            status_code, code, message = (
                422,
                ErrorCode.VALIDATION_ERROR,
                "Request validation failed",
            )
            details = response.data
        elif isinstance(exc, exceptions.Throttled):
            status_code = 429
            code = ErrorCode.RATE_LIMITED
            retry_after = math.ceil(exc.wait) if exc.wait is not None else None
            message = (
                f"Too many requests. Try again in {retry_after} seconds."
                if retry_after is not None
                else "Too many requests. Please wait before trying again."
            )
            details = {"retryAfterSeconds": retry_after}
        elif isinstance(
            exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)
        ):
            status_code, code, message = (
                401,
                ErrorCode.UNAUTHORIZED,
                "Authentication is required or invalid",
            )
            details = None
        elif isinstance(exc, exceptions.PermissionDenied):
            status_code, code, message = 403, ErrorCode.FORBIDDEN, "Permission denied"
            details = None
        elif isinstance(exc, exceptions.NotFound):
            status_code, code, message = 404, ErrorCode.NOT_FOUND, "Resource not found"
            details = None
        elif isinstance(
            exc, (exceptions.ParseError, exceptions.UnsupportedMediaType)
        ):
            status_code, code, message = 400, ErrorCode.BAD_REQUEST, "Malformed request"
            details = response.data
        else:
            status_code = response.status_code
            code = ErrorCode.BAD_REQUEST if status_code < 500 else ErrorCode.INTERNAL_ERROR
            details = None
            if status_code >= 500:
                logger.exception(
                    "api_request_failed",
                    extra={"exception_type": type(exc).__name__},
                )
            message = (
                "Request could not be processed"
                if status_code < 500
                else "An internal error occurred"
            )
        response.data = {"error": {"code": code.value, "message": message, "details": details}}
        response.status_code = status_code
        return response

    logger.exception("unhandled_api_exception")
    return Response(
        {
            "error": {
                "code": ErrorCode.INTERNAL_ERROR.value,
                "message": "An internal error occurred",
                "details": None,
            }
        },
        status=500,
    )
