from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import services
from .filters import SessionFilter
from .models import Session
from .serializers import CancelSessionSerializer, SessionSerializer


class SessionViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Book, list, reschedule and cancel training sessions (sessions are never hard-deleted).

    Errors: **400** invalid data, **409** overlapping booking / invalid state transition,
    **422** trainer not working at that time or inactive.
    """

    queryset = Session.objects.select_related("client", "trainer")
    serializer_class = SessionSerializer
    filterset_class = SessionFilter
    ordering_fields = ["start_time", "created_at"]
    search_fields = ["client__first_name", "client__last_name", "trainer__first_name", "trainer__last_name"]

    @extend_schema(
        request=CancelSessionSerializer,
        responses={200: SessionSerializer, 409: OpenApiResponse(description="Already cancelled or completed")},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a scheduled session, freeing the trainer's and client's slot."""
        session = self.get_object()
        payload = CancelSessionSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        session = services.cancel_session(session, payload.validated_data["reason"])
        return Response(self.get_serializer(session).data)

    @extend_schema(
        request=None,
        responses={200: SessionSerializer, 409: OpenApiResponse(description="Not scheduled or not started yet")},
    )
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Mark a session that has already started as completed."""
        session = services.complete_session(self.get_object())
        return Response(self.get_serializer(session).data)
