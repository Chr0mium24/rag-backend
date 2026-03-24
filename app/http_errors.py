from __future__ import annotations

from fastapi import HTTPException, status

from adapters.common.errors import (
    AdapterConfigError,
    AdapterError,
    AdapterInputError,
    AdapterRequestError,
    AdapterResponseError,
)


def adapter_error_detail(exc: Exception) -> dict:
    if isinstance(exc, AdapterError):
        return {
            "type": type(exc).__name__,
            "provider": exc.provider,
            "operation": exc.operation,
            "message": exc.message,
            "details": exc.details,
        }
    return {
        "type": type(exc).__name__,
        "provider": None,
        "operation": None,
        "message": str(exc),
        "details": {},
    }


def to_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, AdapterInputError):
        code = status.HTTP_400_BAD_REQUEST
    elif isinstance(exc, AdapterConfigError):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exc, (AdapterRequestError, AdapterResponseError)):
        code = status.HTTP_502_BAD_GATEWAY
    elif isinstance(exc, AdapterError):
        code = status.HTTP_400_BAD_REQUEST
    else:
        code = status.HTTP_500_INTERNAL_SERVER_ERROR
    return HTTPException(status_code=code, detail=adapter_error_detail(exc))


def message_http_exception(status_code: int, message: str, **extra: object) -> HTTPException:
    detail = {"message": message}
    detail.update(extra)
    return HTTPException(status_code=status_code, detail=detail)


def service_http_exception(
    exc: Exception,
    *,
    default_status: int = status.HTTP_400_BAD_REQUEST,
    not_found_status: int | None = None,
) -> HTTPException:
    message = str(exc)
    status_code = default_status
    if not_found_status is not None and "not found" in message.lower():
        status_code = not_found_status
    return message_http_exception(status_code, message)
