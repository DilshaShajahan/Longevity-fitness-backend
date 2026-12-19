from django.db.models import ProtectedError

from .exceptions import ConflictError


class ProtectedDeleteMixin:
    """Translate PROTECT violations into a clear 409 instead of a 500."""

    protected_message = "This record cannot be deleted because other records depend on it. Deactivate it instead."

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ConflictError(self.protected_message) from exc
