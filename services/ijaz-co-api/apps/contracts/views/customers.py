from rest_framework.response import Response

from apps.contracts.permissions import RoleRequired
from apps.contracts.views.base import OperationAPIView
from apps.customers import services
from apps.customers.serializers import (
    CreateCustomerRequestSerializer,
    CustomerPathParamsSerializer,
    CustomersListQuerySerializer,
    WholesaleReviewRequestSerializer,
)


class CreateCustomerView(OperationAPIView):
    required_roles = ("cashier", "accountant")

    def get_permissions(self):
        return [RoleRequired()]

    def get(self, request):
        return self.query(request, CustomersListQuerySerializer, services.list_customers)

    def post(self, request):
        return self.body(
            request,
            CreateCustomerRequestSerializer,
            services.create_customer,
            status_code=201,
        )


class SubmitWholesaleReviewView(OperationAPIView):
    def post(self, request, customerId: str):
        params = self.path({"customerId": customerId}, CustomerPathParamsSerializer)
        payload = self.body_payload(request, WholesaleReviewRequestSerializer)
        return Response(
            services.submit_wholesale_review(params["customerId"], payload, request.user),
            status=202,
        )
