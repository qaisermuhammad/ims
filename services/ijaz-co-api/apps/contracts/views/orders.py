from rest_framework.response import Response

from apps.contracts.permissions import RoleRequired
from apps.contracts.serializers import SalesDayQuerySerializer
from apps.contracts.views.base import OperationAPIView
from apps.credit import services as credit_services
from apps.orders import services
from apps.orders.serializers import (
    CreateOrderRequestSerializer,
    CreatePosSaleRequestSerializer,
    OrderPathParamsSerializer,
    SyncChangesQuerySerializer,
    SyncOperationsRequestSerializer,
)


class ListRecentSalesView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier", "accountant")

    def get(self, request):
        return self.query(request, SalesDayQuerySerializer, services.list_recent_sales)


class CreateOrderView(OperationAPIView):
    def post(self, request):
        return self.body(
            request,
            CreateOrderRequestSerializer,
            lambda payload: services.create_order(payload, request.user),
            status_code=201,
        )


class GetOrderView(OperationAPIView):
    def get(self, request, orderId: str):
        params = self.path({"orderId": orderId}, OrderPathParamsSerializer)
        return Response(services.get_order(params["orderId"], request.user))


class CreatePosSaleView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier",)

    def post(self, request):
        return self.body(
            request,
            CreatePosSaleRequestSerializer,
            lambda payload: services.create_pos_sale(payload, request.user),
            status_code=201,
        )


class SubmitSyncOperationsView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier",)

    def post(self, request):
        payload = self.body_payload(request, SyncOperationsRequestSerializer)
        result = credit_services.submit_sync_operations(payload, request.user)
        status_code = 207 if any(row["status"] == "rejected" for row in result["results"]) else 200
        return Response(result, status=status_code)


class GetSyncChangesView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier",)

    def get(self, request):
        query = self.query_payload(request, SyncChangesQuerySerializer)
        return Response(credit_services.get_sync_changes(query["cursor"]))
