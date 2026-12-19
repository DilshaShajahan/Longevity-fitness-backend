from rest_framework import viewsets

from apps.core.mixins import ProtectedDeleteMixin

from .models import Client
from .serializers import ClientSerializer


class ClientViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """CRUD for clients. Clients with sessions/assessments cannot be deleted; deactivate them instead."""

    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    filterset_fields = ["is_active", "gender"]
    search_fields = ["first_name", "last_name", "email", "phone"]
    ordering_fields = ["last_name", "first_name", "created_at"]
