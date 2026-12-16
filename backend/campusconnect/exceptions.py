"""Custom DRF exception handler ensuring consistent error envelopes."""

from rest_framework import status
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    detail = response.data
    if isinstance(detail, dict) and "detail" in detail and len(detail) == 1:
        message = str(detail["detail"])
        errors = None
    else:
        message = "Request failed."
        errors = detail

    response.data = {
        "error": {
            "status": response.status_code,
            "code": _status_to_code(response.status_code),
            "message": message,
            "details": errors,
        }
    }
    return response


def _status_to_code(status_code: int) -> str:
    mapping = {
        status.HTTP_400_BAD_REQUEST: "validation_error",
        status.HTTP_401_UNAUTHORIZED: "authentication_required",
        status.HTTP_403_FORBIDDEN: "permission_denied",
        status.HTTP_404_NOT_FOUND: "not_found",
        status.HTTP_409_CONFLICT: "conflict",
        status.HTTP_422_UNPROCESSABLE_ENTITY: "unprocessable_entity",
    }
    return mapping.get(status_code, "error")
