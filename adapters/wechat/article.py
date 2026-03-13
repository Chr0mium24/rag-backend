from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict

from adapters.common import (
    AdapterError,
    AdapterInputError,
    AdapterResponseError,
    get_env,
    request_with_retry,
)

DEFAULT_BASE_URL = "https://down.mptext.top"
DOWNLOAD_PATH = "/api/public/v1/download"
SUPPORTED_FORMATS = {"auto", "html", "markdown", "text", "json"}
REQUEST_FORMATS = {"html", "markdown", "text", "json"}


class WechatBaseResp(TypedDict, total=False):
    ret: int
    err_msg: str


class WechatArticleJson(TypedDict, total=False):
    base_resp: WechatBaseResp


def _looks_like_shell_html(html: str) -> bool:
    shell_markers = (
        'id="js_base_container"></div>',
        "share_content_page",
        "img_swiper_placeholder",
    )
    if all(marker in html for marker in shell_markers) and len(html) < 9000:
        return True
    if "cdn-cgi/challenge-platform" in html and len(html) < 10000:
        return True
    return False


def _extract_text_from_json(data: dict[str, Any]) -> str:
    for key in ("content_noencode", "contentNoEncode", "articleInnerHtml", "content"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _get_base_url(base_url: str | None = None) -> str:
    value = base_url or get_env("WECHAT_EXPORTER_BASE_URL") or DEFAULT_BASE_URL
    return value.rstrip("/")


def _request_download(url: str, fmt: str, base_url: str | None = None, timeout: int = 30):
    if fmt not in REQUEST_FORMATS:
        raise AdapterInputError(
            message="Unsupported wechat download format",
            provider="wechat",
            operation="download",
            details={"format": fmt},
        )

    endpoint = f"{_get_base_url(base_url)}{DOWNLOAD_PATH}"
    response = request_with_retry(
        method="GET",
        url=endpoint,
        provider="wechat",
        operation="download",
        params={"url": url, "format": fmt},
        timeout=timeout,
    )
    if response.status_code == 204 or not response.content:
        raise AdapterResponseError(
            message="WeChat download API returned empty content",
            provider="wechat",
            operation="download",
            details={"url": url, "base_url": _get_base_url(base_url), "format": fmt},
        )
    return response


def get_wechat_article_content(
    url: str,
    fmt: str = "auto",
    base_url: str | None = None,
    timeout: int = 30,
) -> str | WechatArticleJson:
    if fmt not in SUPPORTED_FORMATS:
        raise AdapterInputError(
            message="Unsupported wechat download format",
            provider="wechat",
            operation="get_content",
            details={"format": fmt},
        )

    if fmt == "auto":
        try:
            html = get_wechat_article_content(
                url=url,
                fmt="html",
                base_url=base_url,
                timeout=timeout,
            )
            if isinstance(html, str) and not _looks_like_shell_html(html):
                return html
        except AdapterError:
            pass
        return get_wechat_article_content(
            url=url,
            fmt="json",
            base_url=base_url,
            timeout=timeout,
        )

    response = _request_download(url=url, fmt=fmt, base_url=base_url, timeout=timeout)

    if fmt == "json":
        try:
            data = response.json()
        except Exception as exc:  # noqa: BLE001
            sample = response.text[:300]
            raise AdapterResponseError(
                message="WeChat API did not return JSON",
                provider="wechat",
                operation="get_content",
                details={"body_preview": sample, "url": url, "format": fmt},
            ) from exc
        base_resp = data.get("base_resp", {})
        if base_resp and base_resp.get("ret", 0) != 0:
            raise AdapterResponseError(
                message="WeChat API returned business error",
                provider="wechat",
                operation="get_content",
                details={"response": data},
            )
        return data

    text = response.text
    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        data = response.json()
        base_resp = data.get("base_resp", {})
        if base_resp and base_resp.get("ret", 0) != 0:
            raise AdapterResponseError(
                message="WeChat API returned business error",
                provider="wechat",
                operation="get_content",
                details={"response": data},
            )
        if isinstance(data, dict):
            extracted = _extract_text_from_json(data)
            if extracted:
                return extracted
    return text


def download_wechat_article(
    url: str,
    output_path: str | Path,
    fmt: str = "auto",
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
