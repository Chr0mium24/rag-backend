from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import urlparse

from adapters.common import (
    AdapterInputError,
    AdapterResponseError,
    request_json,
    require_env,
)

TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
OCR_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic"
API_KEY_ENV = "BAIDU_OCR_API_KEY"
SECRET_KEY_ENV = "BAIDU_OCR_SECRET_KEY"
DATA_URI_PREFIX = "data:"
_BASE64_PATTERN = re.compile(r"^[A-Za-z0-9+/=_\-\s]+$")

OCR_OPTIONS = {
    "detect_direction": "false",
    "detect_language": "false",
    "paragraph": "false",
    "probability": "false",
}


def _get_access_token() -> str:
    api_key = require_env(API_KEY_ENV)
    secret_key = require_env(SECRET_KEY_ENV)

    params = {
        "grant_type": "client_credentials",
        "client_id": api_key,
        "client_secret": secret_key,
    }
    data = request_json(
        method="POST",
        url=TOKEN_URL,
        provider="ocr",
        operation="get_access_token",
        params=params,
        timeout=15,
    )
    token = data.get("access_token")
    if not token:
        raise AdapterResponseError(
            message="Missing access_token in response",
            provider="ocr",
            operation="get_access_token",
            details={"response": data},
        )
    return str(token)


def _ocr_general_basic(payload: dict[str, str], operation: str) -> dict[str, Any]:
    access_token = _get_access_token()
    url = f"{OCR_URL}?access_token={access_token}"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }
    data = request_json(
        method="POST",
        url=url,
        provider="ocr",
        operation=operation,
        data=payload,
        headers=headers,
        timeout=30,
    )
    if "error_code" in data:
        raise AdapterResponseError(
            message="Baidu OCR returned error",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )
    return data


def _words_from_response(data: dict[str, Any], operation: str) -> str:
    words_result = data.get("words_result", [])
    if not isinstance(words_result, list):
        raise AdapterResponseError(
            message="Baidu OCR words_result is invalid",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )
    words = [item["words"] for item in words_result if isinstance(item, dict) and "words" in item]
    return "\n".join(words)


def _normalize_base64_image(image_base64: str) -> str:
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
    return base64.b64encode(decoded).decode("utf-8")


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def ocr_text_from_file(file_obj: BinaryIO) -> str:
    image_bytes = file_obj.read()
    if not image_bytes:
        raise AdapterInputError(
            message="Input file handle is empty.",
            provider="ocr",
            operation="ocr_text_from_file",
        )
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    data = _ocr_general_basic(
        payload={"image": image_b64, **OCR_OPTIONS},
        operation="ocr_text_from_file",
    )
    return _words_from_response(data, operation="ocr_text_from_file")


def ocr_text_from_base64(image_base64: str) -> str:
    normalized_b64 = _normalize_base64_image(image_base64)
    data = _ocr_general_basic(
        payload={"image": normalized_b64, **OCR_OPTIONS},
        operation="ocr_text_from_base64",
    )
    return _words_from_response(data, operation="ocr_text_from_base64")


def ocr_text_from_url(image_url: str) -> str:
    cleaned_url = image_url.strip()
    if not cleaned_url or not _is_http_url(cleaned_url):
        raise AdapterInputError(
            message="Input URL is invalid. Expect http/https URL.",
            provider="ocr",
            operation="ocr_text_from_url",
            details={"url": image_url},
        )
    data = _ocr_general_basic(
        payload={"url": cleaned_url, **OCR_OPTIONS},
        operation="ocr_text_from_url",
    )
    return _words_from_response(data, operation="ocr_text_from_url")


def ocr_text_from_path(path: str) -> str:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise AdapterInputError(
            message="Input path does not exist or is not a file.",
            provider="ocr",
            operation="ocr_text_from_path",
            details={"path": path},
        )
    with file_path.open("rb") as file_obj:
        return ocr_text_from_file(file_obj)
