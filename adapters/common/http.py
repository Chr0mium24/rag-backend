from __future__ import annotations

import time
from typing import Any

import requests

from adapters.common.env import get_env
from adapters.common.errors import AdapterRequestError, AdapterResponseError

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


def _float_env(name: str, default: float) -> float:
    raw = get_env(name)
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _int_env(name: str, default: int) -> int:
    raw = get_env(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _default_headers(extra_headers: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "User-Agent": get_env("ADAPTER_USER_AGENT", DEFAULT_USER_AGENT) or DEFAULT_USER_AGENT
    }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def request_with_retry(
    *,
    method: str,
    url: str,
    provider: str,
    operation: str,
    params: dict[str, Any] | None = None,
    data: Any = None,
    json: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float | None = None,
    retries: int | None = None,
    retry_status_codes: set[int] | None = None,
) -> requests.Response:
    timeout_value = timeout if timeout is not None else _float_env("ADAPTER_HTTP_TIMEOUT", 20.0)
    retries_value = retries if retries is not None else _int_env("ADAPTER_HTTP_RETRIES", 2)
    retry_codes = retry_status_codes or RETRY_STATUS_CODES
    merged_headers = _default_headers(headers)

    last_exc: Exception | None = None
    for attempt in range(retries_value + 1):
        try:
            response = requests.request(
                method=method,
                url=url,
                params=params,
                data=data,
                json=json,
                headers=merged_headers,
                timeout=timeout_value,
            )
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < retries_value:
                time.sleep(0.25 * (2**attempt))
                continue
            raise AdapterRequestError(
                message="HTTP request failed",
                provider=provider,
                operation=operation,
                details={"url": url, "error": str(exc)},
            ) from exc

        status = response.status_code
        if status in retry_codes and attempt < retries_value:
            time.sleep(0.25 * (2**attempt))
            continue

        if status >= 400:
            body_preview = response.text[:400]
            raise AdapterRequestError(
                message="HTTP status error",
                provider=provider,
                operation=operation,
                details={
                    "url": url,
                    "status_code": status,
                    "body_preview": body_preview,
                },
            )
        return response

    if last_exc:
        raise AdapterRequestError(
            message="HTTP request exhausted retries",
            provider=provider,
            operation=operation,
            details={"url": url, "error": str(last_exc)},
        ) from last_exc

    raise AdapterRequestError(
        message="HTTP request exhausted retries",
        provider=provider,
        operation=operation,
        details={"url": url},
    )


def request_json(
    *,
    method: str,
    url: str,
    provider: str,
    operation: str,
    params: dict[str, Any] | None = None,
    data: Any = None,
    json: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float | None = None,
    retries: int | None = None,
) -> dict[str, Any]:
    response = request_with_retry(
        method=method,
        url=url,
        provider=provider,
        operation=operation,
        params=params,
        data=data,
        json=json,
        headers=headers,
        timeout=timeout,
        retries=retries,
    )
    try:
        result = response.json()
    except ValueError as exc:
        raise AdapterResponseError(
            message="Response is not valid JSON",
            provider=provider,
            operation=operation,
            details={"url": url, "body_preview": response.text[:400]},
        ) from exc

    if not isinstance(result, dict):
        raise AdapterResponseError(
            message="Response JSON is not an object",
            provider=provider,
            operation=operation,
            details={"url": url, "json_type": type(result).__name__},
        )
    return result


def request_text(
    *,
    method: str,
    url: str,
    provider: str,
    operation: str,
    params: dict[str, Any] | None = None,
    data: Any = None,
    json: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float | None = None,
    retries: int | None = None,
) -> str:
    response = request_with_retry(
        method=method,
        url=url,
        provider=provider,
        operation=operation,
        params=params,
        data=data,
        json=json,
        headers=headers,
        timeout=timeout,
        retries=retries,
    )
    return response.text

