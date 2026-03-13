from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

from adapters.common import get_env

DEFAULT_BASE_URL = "https://down.mptext.top"
DOWNLOAD_PATH = "/api/public/v1/download"
SUPPORTED_FORMATS = {"html", "markdown", "text", "json"}


def _get_base_url(base_url: str | None = None) -> str:
    value = base_url or get_env("WECHAT_EXPORTER_BASE_URL") or DEFAULT_BASE_URL
    return value.rstrip("/")


def _request_download(url: str, fmt: str, base_url: str | None = None, timeout: int = 30) -> requests.Response:
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported format: {fmt}")

    endpoint = f"{_get_base_url(base_url)}{DOWNLOAD_PATH}"
    response = requests.get(
        endpoint,
        params={"url": url, "format": fmt},
        timeout=timeout,
    )
    response.raise_for_status()
    if response.status_code == 204 or not response.content:
        raise RuntimeError(
            "WeChat download API returned empty content. "
            "Check article URL or switch WECHAT_EXPORTER_BASE_URL."
        )
    return response


def get_wechat_article_content(
    url: str,
    fmt: str = "html",
    base_url: str | None = None,
    timeout: int = 30,
) -> str | dict[str, Any]:
    response = _request_download(url=url, fmt=fmt, base_url=base_url, timeout=timeout)

    if fmt == "json":
        try:
            data = response.json()
        except Exception as exc:  # noqa: BLE001
            sample = response.text[:300]
            raise RuntimeError(f"WeChat API did not return JSON: {sample}") from exc
        base_resp = data.get("base_resp", {})
        if base_resp and base_resp.get("ret", 0) != 0:
            raise RuntimeError(f"WeChat API error: {data}")
        return data

    text = response.text
    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        data = response.json()
        base_resp = data.get("base_resp", {})
        if base_resp and base_resp.get("ret", 0) != 0:
            raise RuntimeError(f"WeChat API error: {data}")
    return text


def download_wechat_article(
    url: str,
    output_path: str | Path,
    fmt: str = "html",
    base_url: str | None = None,
    timeout: int = 30,
) -> Path:
    content = get_wechat_article_content(
        url=url,
        fmt=fmt,
        base_url=base_url,
        timeout=timeout,
    )
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "json":
        out_path.write_text(
            json.dumps(content, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        out_path.write_text(str(content), encoding="utf-8")
    return out_path
