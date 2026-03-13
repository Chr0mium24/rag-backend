from __future__ import annotations

import base64
import urllib.parse
from typing import BinaryIO

import requests

from adapters.common import require_env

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
    response = requests.post(TOKEN_URL, params=params, timeout=15)
    response.raise_for_status()

    token = response.json().get("access_token")
    if not token:
        raise RuntimeError(f"Failed to get access_token: {response.text}")
    return str(token)


def ocr_text_from_file(file_obj: BinaryIO) -> str:
    image_bytes = file_obj.read()
    if not image_bytes:
        raise ValueError("Input file handle is empty.")

    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = f"image={urllib.parse.quote_plus(image_b64)}"
    access_token = _get_access_token()
    url = f"{OCR_URL}?access_token={access_token}"

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }
    response = requests.post(
        url,
        headers=headers,
        data=payload.encode("utf-8"),
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    if "error_code" in data:
        raise RuntimeError(f"Baidu OCR error: {data}")

    words = [item["words"] for item in data.get("words_result", []) if "words" in item]
    return "\n".join(words)


def ocr_text_from_path(path: str) -> str:
    with open(path, "rb") as file_obj:
        return ocr_text_from_file(file_obj)

