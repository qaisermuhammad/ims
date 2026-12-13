from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.catalog import services
from apps.catalog.serializers import (
    CreateProductRequestSerializer,
    ProductListQuerySerializer,
    ProductLookupQuerySerializer,
    ProductPathParamsSerializer,
    UpdateProductRequestSerializer,
)
from apps.contracts.permissions import RoleRequired
from apps.contracts.views.base import OperationAPIView


class ListProductsView(OperationAPIView):
    required_roles = ("inventory",)

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [RoleRequired()]

    def get(self, request):
        return self.query(request, ProductListQuerySerializer, services.list_products)

    def post(self, request):
        return self.body(
            request,
            CreateProductRequestSerializer,
            lambda payload: services.create_product(payload, request.user),
            status_code=201,
        )


class GetProductView(OperationAPIView):
    required_roles = ("inventory",)

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [RoleRequired()]

    def patch(self, request, productId: str):
        params = self.path({"productId": productId}, ProductPathParamsSerializer)
        return self.body(
            request,
            UpdateProductRequestSerializer,
            lambda payload: services.update_product(params["productId"], payload, request.user),
        )

    def delete(self, request, productId: str):
        params = self.path({"productId": productId}, ProductPathParamsSerializer)
        return Response(services.delete_product(params["productId"]))

    def get(self, request, productId: str):
        params = self.path({"productId": productId}, ProductPathParamsSerializer)
        return Response(services.get_product(params["productId"]))


class LookupProductByCodeView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier",)

    def get(self, request):
        query = self.query_payload(request, ProductLookupQuerySerializer)
        return Response(services.lookup_product_by_code(query["code"]))
