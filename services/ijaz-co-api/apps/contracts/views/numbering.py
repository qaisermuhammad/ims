from rest_framework import serializers
from rest_framework.response import Response

from apps.authentication.numbering import next_number
from apps.contracts.permissions import RoleRequired
from apps.contracts.serializers import StrictSerializer
from apps.contracts.views.base import OperationAPIView


class NumberRequest(StrictSerializer):
    kind = serializers.ChoiceField(choices=("RECEIPT", "PAYMENT"))


class ReserveNumberView(OperationAPIView):
    permission_classes = [RoleRequired]
    required_roles = ("cashier", "accountant", "procurement")

    def post(self, request):
        payload = NumberRequest(data=request.data)
        payload.is_valid(raise_exception=True)
        return Response({"number": next_number(payload.validated_data["kind"])}, status=201)
