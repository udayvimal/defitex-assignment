"""Domain errors and a DRF exception handler that turns them into clean JSON responses."""
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "invalid"

    def __init__(self, message: str, **extra):
        super().__init__(message)
        self.message = message
        self.extra = extra


class PermissionDenied(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class StaleVersion(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "stale_version"


class InvalidTransition(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "invalid_transition"


class Conflict(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(
            {"error": exc.code, "detail": exc.message, **exc.extra}, status=exc.status_code
        )
    return drf_exception_handler(exc, context)
