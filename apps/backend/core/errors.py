"""Domain errors and the API error format (``{"error": "<message>"}``)."""

from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class DomainError(Exception):
    """A business-rule violation; becomes HTTP 400 with its message."""

    status_code = 400


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


def _first_message(detail) -> str:
    if isinstance(detail, dict):
        key, value = next(iter(detail.items()))
        message = _first_message(value)
        return message if key in {"non_field_errors", "detail"} else f"{key}: {message}"
    if isinstance(detail, list):
        return _first_message(detail[0]) if detail else "Dữ liệu không hợp lệ."
    return str(detail)


def api_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response({"error": str(exc)}, status=exc.status_code)
    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException):
        message = _first_message(exc.detail)
        if isinstance(exc, ValidationError):
            response.data = {"error": message, "fields": exc.detail}
        else:
            response.data = {"error": message}
    return response
