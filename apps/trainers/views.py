from rest_framework import viewsets

from apps.core.mixins import ProtectedDeleteMixin

from .models import Trainer, TrainerAvailability
from .serializers import TrainerAvailabilitySerializer, TrainerSerializer


class TrainerViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """CRUD for trainers. Trainers with sessions cannot be deleted; deactivate them instead."""

    queryset = Trainer.objects.all()
    serializer_class = TrainerSerializer
    filterset_fields = ["is_active", "specialization"]
    search_fields = ["first_name", "last_name", "email", "specialization"]
    ordering_fields = ["last_name", "first_name", "created_at"]


class TrainerAvailabilityViewSet(viewsets.ModelViewSet):
    """Weekly working windows used to validate bookings. Filter with ?trainer=<id>&weekday=<0-6>."""

    queryset = TrainerAvailability.objects.select_related("trainer")
    serializer_class = TrainerAvailabilitySerializer
    filterset_fields = ["trainer", "weekday"]
    ordering_fields = ["weekday", "start_time"]
