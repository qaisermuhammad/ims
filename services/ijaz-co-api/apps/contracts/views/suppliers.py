from rest_framework.response import Response

from apps.contracts.permissions import RoleRequired
from apps.contracts.views.base import OperationAPIView
from apps.suppliers import services
from apps.suppliers.serializers import (
    CreateSupplierRequestSerializer,
    ReceiveSupplierPurchaseRequestSerializer,
    SupplierLedgerQuerySerializer,
    SupplierListQuerySerializer,
    SupplierPathParamsSerializer,
    SupplierPaymentRequestSerializer,
)


class ListCreateSuppliersView(OperationAPIView):
    def get_permissions(self):
        self.required_roles = (
            ("procurement", "accountant") if self.request.method == "GET" else ("procurement",)
        )
        return [RoleRequired()]

    def get(self, request):
        return self.query(request, SupplierListQuerySerializer, services.list_suppliers)

    def post(self, request):
        return self.body(
            request,
            CreateSupplierRequestSerializer,
            services.create_supplier,
            status_code=201,
        )


class SupplierLedgerView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("procurement", "accountant")

    def get(self, request, supplierId: str):
        params = self.path({"supplierId": supplierId}, SupplierPathParamsSerializer)
        query = self.query_payload(request, SupplierLedgerQuerySerializer)
        return Response(services.supplier_ledger(params["supplierId"], query["limit"]))


class ReceiveSupplierPurchaseView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("procurement",)

    def post(self, request, supplierId: str):
        params = self.path({"supplierId": supplierId}, SupplierPathParamsSerializer)
        return self.body(
            request,
            ReceiveSupplierPurchaseRequestSerializer,
            lambda payload: services.receive_purchase(params["supplierId"], payload, request.user),
            status_code=201,
        )


class RecordSupplierPaymentView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)

    def post(self, request, supplierId: str):
        params = self.path({"supplierId": supplierId}, SupplierPathParamsSerializer)
        return self.body(
            request,
            SupplierPaymentRequestSerializer,
            lambda payload: services.record_payment(params["supplierId"], payload, request.user),
            status_code=201,
        )
