from __future__ import annotations

from typing import Any, Callable

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.contracts.api_utils import validate_input


class OperationAPIView(APIView):
    def body_payload(self, request: Request, serializer_type: type) -> dict[str, Any]:
        return validate_input(serializer_type, request.data)

    def query_payload(self, request: Request, serializer_type: type) -> dict[str, Any]:
        return validate_input(serializer_type, request.query_params, status_code=400)

    def body(
        self,
        request: Request,
        serializer_type: type,
        operation: Callable[..., dict[str, Any]],
        *,
        status_code: int = 200,
        extra: tuple[Any, ...] = (),
    ) -> Response:
        payload = self.body_payload(request, serializer_type)
        return Response(operation(payload, *extra), status=status_code)

    def query(
        self,
        request: Request,
        serializer_type: type,
        operation: Callable[..., dict[str, Any]],
    ) -> Response:
        query = self.query_payload(request, serializer_type)
        return Response(operation(query))

    def path(
        self,
        raw_path: dict[str, str],
        serializer_type: type,
    ) -> dict[str, Any]:
        return validate_input(serializer_type, raw_path, status_code=400)
