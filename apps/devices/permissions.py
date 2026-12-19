from rest_framework.permissions import BasePermission

from .authentication import DeviceUser


class IsNotDevice(BasePermission):
    """Devices may push readings but must not read other sessions' data."""

    def has_permission(self, request, view):
        return not isinstance(request.user, DeviceUser)
