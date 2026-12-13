from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.authentication import admin_services
from apps.authentication.admin_serializers import (
    CreateStaffUserSerializer,
    DeactivateUserSerializer,
    StaffUserQuerySerializer,
    UpdateStaffUserSerializer,
    UserIdPathSerializer,
)
from apps.contracts.permissions import OwnerOnly
from apps.contracts.views.base import OperationAPIView


class StaffUsersView(OperationAPIView):
    permission_classes = [OwnerOnly]

    def get(self, request):
        return self.query(request, StaffUserQuerySerializer, admin_services.list_staff_users)

    def post(self, request):
        return self.body(
            request,
            CreateStaffUserSerializer,
            lambda payload: admin_services.create_staff_user(payload, request.user),
            status_code=201,
        )


class StaffUserDetailView(OperationAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_changes"
    permission_classes = [OwnerOnly]

    def patch(self, request, userId: str):
        params = self.path({"userId": userId}, UserIdPathSerializer)
        payload = self.body_payload(request, UpdateStaffUserSerializer)
        return Response(admin_services.update_staff_user(params["userId"], payload, request.user))

    def delete(self, request, userId: str):
        params = self.path({"userId": userId}, UserIdPathSerializer)
        payload = self.body_payload(request, DeactivateUserSerializer)
        return Response(
            admin_services.update_staff_user(
                params["userId"], {**payload, "isActive": False}, request.user
            )
        )
