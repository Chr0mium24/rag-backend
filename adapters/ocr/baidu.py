from __future__ import annotations

import base64
import urllib.parse
from typing import BinaryIO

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


def ocr_text_from_file(file_obj: BinaryIO) -> str:
    image_bytes = file_obj.read()
    if not image_bytes:
        raise AdapterInputError(
            message="Input file handle is empty.",
            provider="ocr",
            operation="ocr_text_from_file",
        )

    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = f"image={urllib.parse.quote_plus(image_b64)}"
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
        operation="general_basic",
        data=payload.encode("utf-8"),
        headers=headers,
        timeout=30,
    )

    if "error_code" in data:
        raise AdapterResponseError(
            message="Baidu OCR returned error",
            provider="ocr",
            operation="general_basic",
            details={"response": data},
        )

    words = [item["words"] for item in data.get("words_result", []) if "words" in item]
    return "\n".join(words)


def ocr_text_from_path(path: str) -> str:
    with open(path, "rb") as file_obj:
        return ocr_text_from_file(file_obj)
