from apps.contracts.permissions import StaffOnly
from apps.contracts.views.base import OperationAPIView
from apps.uploads import services
from apps.uploads.serializers import CreateUploadRequestSerializer


class CreateUploadView(OperationAPIView):
    permission_classes = [StaffOnly]

    def post(self, request):
        return self.body(
            request,
            CreateUploadRequestSerializer,
            lambda payload: services.create_upload(payload, request.user),
            status_code=201,
        )
