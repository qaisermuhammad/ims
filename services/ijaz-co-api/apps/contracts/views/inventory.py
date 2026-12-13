from rest_framework.response import Response

from apps.contracts.permissions import RoleRequired
from apps.contracts.views.base import OperationAPIView
from apps.inventory import services
from apps.inventory.serializers import (
    InventoryListQuerySerializer,
    InventoryProductPathParamsSerializer,
    StockAdjustmentRequestSerializer,
)


class ListInventoryView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier", "inventory", "procurement", "accountant")

    def get(self, request):
        return self.query(request, InventoryListQuerySerializer, services.list_inventory)


class AdjustInventoryView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("inventory",)

    def patch(self, request, productId: str):
        params = self.path({"productId": productId}, InventoryProductPathParamsSerializer)
        payload = self.body_payload(request, StockAdjustmentRequestSerializer)
        return Response(services.adjust_inventory(params["productId"], payload, request.user))
