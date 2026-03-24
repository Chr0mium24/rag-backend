from __future__ import annotations

import base64
from pathlib import Path
import re
from typing import Any, BinaryIO
from urllib.parse import urlparse

import requests

from adapters.common import (
    AdapterInputError,
    AdapterRequestError,
    AdapterResponseError,
    get_env,
    request_with_retry,
)

WXOCR_SERVER_URL_ENV = "WXOCR_SERVER_URL"
DEFAULT_WXOCR_SERVER_URL = "http://127.0.0.1:8080/ocr"
WXOCR_TIMEOUT_ENV = "WXOCR_TIMEOUT"
DEFAULT_WXOCR_TIMEOUT = 30.0
DATA_URI_PREFIX = "data:"
_BASE64_PATTERN = re.compile(r"^[A-Za-z0-9+/=_\-\s]+$")


def _float_env(name: str, default: float) -> float:
    raw = (get_env(name, "") or "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_server_url() -> str:
    value = (get_env(WXOCR_SERVER_URL_ENV, DEFAULT_WXOCR_SERVER_URL) or DEFAULT_WXOCR_SERVER_URL).strip()
    if not value:
        raise AdapterInputError(
            message="WXOCR server URL is empty.",
            provider="ocr",
            operation="config",
        )
    return value


def _normalize_base64_image(image_base64: str) -> bytes:
    raw = image_base64.strip()
    if not raw:
        raise AdapterInputError(
            message="Input base64 string is empty.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )

    if raw.startswith(DATA_URI_PREFIX):
        _, _, raw = raw.partition(",")
        raw = raw.strip()
        if not raw:
            raise AdapterInputError(
                message="Data URI does not contain base64 payload.",
                provider="ocr",
                operation="ocr_text_from_base64",
            )

    raw = "".join(raw.split())
    raw = raw.replace("-", "+").replace("_", "/")
    if not _BASE64_PATTERN.match(raw):
        raise AdapterInputError(
            message="Input is not valid base64 content.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )

    padding = len(raw) % 4
    if padding:
        raw += "=" * (4 - padding)

    try:
        decoded = base64.b64decode(raw, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise AdapterInputError(
            message="Input is not valid base64 content.",
            provider="ocr",
            operation="ocr_text_from_base64",
        ) from exc

    if not decoded:
        raise AdapterInputError(
            message="Decoded base64 image is empty.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )
    return decoded


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _extract_text(data: dict[str, Any], *, operation: str) -> str:
    errcode = data.get("errcode", 0)
    if int(errcode or 0) != 0:
        raise AdapterResponseError(
            message="wxocr returned non-zero errcode",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )

    blocks = data.get("ocr_response", [])
    if not isinstance(blocks, list):
        raise AdapterResponseError(
            message="wxocr ocr_response is invalid",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )

    texts = [str(item.get("text", "")).strip() for item in blocks if isinstance(item, dict) and item.get("text")]
    return "\n".join(text for text in texts if text)


def _ocr_image_bytes(image_bytes: bytes, *, file_name: str, operation: str) -> str:
    if not image_bytes:
        raise AdapterInputError(
            message="Input image is empty.",
            provider="ocr",
            operation=operation,
        )

    timeout = _float_env(WXOCR_TIMEOUT_ENV, DEFAULT_WXOCR_TIMEOUT)
    server_url = _get_server_url()
    try:
        response = requests.post(
            server_url,
            files={"image": (file_name, image_bytes, "application/octet-stream")},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise AdapterRequestError(
            message="Failed to call local wxocr server",
            provider="ocr",
            operation=operation,
            details={"url": server_url, "error": str(exc)},
        ) from exc

    if response.status_code >= 400:
        raise AdapterRequestError(
            message="wxocr server returned HTTP error",
            provider="ocr",
            operation=operation,
            details={
                "url": server_url,
                "status_code": response.status_code,
                "body_preview": response.text[:400],
            },
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise AdapterResponseError(
            message="wxocr response is not valid JSON",
            provider="ocr",
            operation=operation,
            details={"url": server_url, "body_preview": response.text[:400]},
        ) from exc

    if not isinstance(data, dict):
        raise AdapterResponseError(
            message="wxocr response JSON is not an object",
            provider="ocr",
            operation=operation,
            details={"url": server_url, "json_type": type(data).__name__},
        )

    if data.get("error"):
        raise AdapterResponseError(
            message="wxocr server returned error payload",
            provider="ocr",
            operation=operation,
            details={"url": server_url, "response": data},
        )
    return _extract_text(data, operation=operation)


def _download_url_bytes(image_url: str, *, operation: str) -> bytes:
    response = request_with_retry(
        method="GET",
        url=image_url,
        provider="ocr",
        operation=operation,
        timeout=20,
        retries=2,
    )
    content = response.content
    if not content:
        raise AdapterResponseError(
            message="Downloaded image is empty.",
            provider="ocr",
            operation=operation,
            details={"url": image_url},
        )
    return content


def ocr_text_from_file(file_obj: BinaryIO) -> str:
    image_bytes = file_obj.read()
    return _ocr_image_bytes(image_bytes, file_name="upload.bin", operation="ocr_text_from_file")


def ocr_text_from_base64(image_base64: str) -> str:
    return _ocr_image_bytes(
        _normalize_base64_image(image_base64),
        file_name="upload-from-base64.bin",
        operation="ocr_text_from_base64",
    )


def ocr_text_from_url(image_url: str) -> str:
    cleaned_url = image_url.strip()
    if not cleaned_url or not _is_http_url(cleaned_url):
        raise AdapterInputError(
            message="Input URL is invalid. Expect http/https URL.",
            provider="ocr",
            operation="ocr_text_from_url",
            details={"url": image_url},
        )
    image_bytes = _download_url_bytes(cleaned_url, operation="ocr_text_from_url")
    suffix = Path(urlparse(cleaned_url).path).suffix or ".bin"
    return _ocr_image_bytes(image_bytes, file_name=f"downloaded{suffix}", operation="ocr_text_from_url")


def ocr_text_from_path(path: str) -> str:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise AdapterInputError(
            message="Input path does not exist or is not a file.",
            provider="ocr",
            operation="ocr_text_from_path",
            details={"path": path},
        )
    return _ocr_image_bytes(file_path.read_bytes(), file_name=file_path.name, operation="ocr_text_from_path")
