from pathlib import Path

import yaml
from django.conf import settings
from django.http import HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.contracts.views.base import OperationAPIView


class OpenApiView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        spec_path = settings.BASE_DIR.parent.parent / "contracts" / "openapi" / "openapi.yaml"
        with Path(spec_path).open(encoding="utf-8") as spec_file:
            return Response(yaml.safe_load(spec_file))


class ApiDocsView(OperationAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return HttpResponse(
            "<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Ijaz &amp; Co API</title><h1>Ijaz &amp; Co Business API</h1>"
            "<p>OpenAPI 3.1 contract: <a href='/api/openapi.json'>/api/openapi.json</a></p>"
            "<p>Protected operations require an application JWT. "
            "Public routes: health and catalog.</p>"
            "</html>",
            content_type="text/html; charset=utf-8",
        )
