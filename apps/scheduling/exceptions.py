from rest_framework import status
from rest_framework.exceptions import APIException


class BookingConflict(APIException):
    """409 - the slot is already taken by the trainer or the client."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "The requested time slot conflicts with an existing booking."
    default_code = "booking_conflict"


class TrainerUnavailable(APIException):
    """422 - the trainer does not work at the requested time (or is inactive)."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = "The trainer is not available at the requested time."
    default_code = "trainer_unavailable"
