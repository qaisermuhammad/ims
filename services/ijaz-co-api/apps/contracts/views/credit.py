from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.contracts.permissions import RoleRequired
from apps.contracts.serializers import CursorPaginationQuerySerializer
from apps.contracts.views.base import OperationAPIView
from apps.credit import services
from apps.credit.serializers import (
    AccountPathParamsSerializer,
    CreditAccountsQuerySerializer,
    CreditLimitRequestSerializer,
    CreditPaymentRequestSerializer,
    RecoveryExportsQuerySerializer,
)


class ListCreditPaymentsView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)

    def get(self, request):
        return self.query(request, CursorPaginationQuerySerializer, services.list_payments)


class ListCreditAccountsView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)

    def get(self, request):
        return self.query(request, CreditAccountsQuerySerializer, services.list_accounts)


class RecordCreditPaymentView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)

    def post(self, request, accountId: str):
        params = self.path({"accountId": accountId}, AccountPathParamsSerializer)
        payload = self.body_payload(request, CreditPaymentRequestSerializer)
        return Response(
            services.record_payment(params["accountId"], payload, request.user),
            status=201,
        )


class RequestCreditLimitView(OperationAPIView):
    def post(self, request):
        return self.body(
            request,
            CreditLimitRequestSerializer,
            lambda payload: services.request_credit_limit(payload, request.user),
            status_code=202,
        )


class ListRecoveryExportsView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reports"

    def get(self, request):
        return self.query(request, RecoveryExportsQuerySerializer, services.list_recovery_exports)


class CreditStatementView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("accountant",)

    def get(self, request, accountId: str):
        params = self.path({"accountId": accountId}, AccountPathParamsSerializer)
        return Response(services.account_statement(params["accountId"]))
