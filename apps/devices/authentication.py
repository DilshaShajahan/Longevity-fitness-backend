"""API-key authentication for hardware devices (``X-Device-Key`` header)."""
import hmac

from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

HEADER = "X-Device-Key"


class DeviceUser:
    """Minimal principal representing an authenticated device (not a staff user)."""

    pk = None
    username = "device"
    is_active = True
    is_staff = False
    is_anonymous = False
    is_authenticated = True

    def __str__(self):
        return "device"


class DeviceKeyAuthentication(BaseAuthentication):
    def authenticate(self, request):
        supplied = request.headers.get(HEADER)
        if not supplied:
            return None  # let the next authenticator (token/session) try
        for key in settings.DEVICE_API_KEYS:
            if hmac.compare_digest(supplied.encode(), key.encode()):
                return DeviceUser(), None
        raise AuthenticationFailed("Invalid device key.")

    def authenticate_header(self, request):
        return "DeviceKey"


class DeviceKeyScheme(OpenApiAuthenticationExtension):
    target_class = "apps.devices.authentication.DeviceKeyAuthentication"
    name = "deviceKeyAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": HEADER, "description": "Per-deployment device API key."}
