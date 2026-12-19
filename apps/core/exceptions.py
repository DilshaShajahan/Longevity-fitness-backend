from rest_framework import status
from rest_framework.exceptions import APIException


class ConflictError(APIException):
    """HTTP 409 - the request is valid but clashes with current resource state."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the resource."
    default_code = "conflict"
