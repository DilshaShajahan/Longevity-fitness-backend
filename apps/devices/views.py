from rest_framework import mixins, viewsets
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from .authentication import DeviceKeyAuthentication
from .filters import DeviceReadingFilter
from .models import DeviceReading
from .permissions import IsNotDevice
from .serializers import DeviceReadingSerializer


class DeviceReadingViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """Ingest and query device telemetry.

    - **POST** accepts either an `X-Device-Key` (devices) or a user token.
    - **GET** is restricted to authenticated users; device keys cannot read data back.
    """

    queryset = DeviceReading.objects.select_related("session")
    serializer_class = DeviceReadingSerializer
    authentication_classes = [DeviceKeyAuthentication, TokenAuthentication, SessionAuthentication]
    filterset_class = DeviceReadingFilter
    ordering_fields = ["recorded_at", "created_at"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsNotDevice()]
