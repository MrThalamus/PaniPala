"""Domain errors and the DRF exception handler (MASTER_PROMPT 3.2).

Every error response has the shape
    {"error": {"code": "...", "message": "...", "fields": {...}}}
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    def __init__(self, code: str, message: str = "", status: int = 400, fields: dict | None = None):
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.status = status
        self.fields = fields or {}

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "fields": self.fields}


def validation_error(fields: dict, message: str = "Invalid input.") -> DomainError:
    """Shortcut for a 400 `validation_error` with per-field codes."""
    return DomainError("validation_error", message, status=400, fields=fields)


def _error(code: str, message: str, fields: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "fields": fields or {}}}


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response({"error": exc.as_dict()}, status=exc.status)

    if isinstance(exc, exceptions.ValidationError):
        detail = exc.detail
        fields = detail if isinstance(detail, dict) else {"non_field_errors": detail}
        return Response(_error("validation_error", "Invalid input.", fields), status=400)

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, Http404):
        code, message = "not_found", "Not found."
    elif isinstance(exc, DjangoPermissionDenied):
        code, message = "permission_denied", "Permission denied."
    elif isinstance(exc, exceptions.APIException):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else exc.default_code
        message = str(exc.detail) if not isinstance(exc.detail, (dict, list)) else str(exc.default_detail)
    else:  # pragma: no cover - drf only handles the types above
        code, message = "error", "Error."
    response.data = _error(code, message)
    return response
