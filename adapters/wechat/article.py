from __future__ import annotations

import html
import json
from pathlib import Path
import re
from typing import Any, Literal, TypedDict
from urllib.parse import urlparse

from adapters.common import (
    AdapterError,
    AdapterInputError,
    AdapterResponseError,
    get_adapter_config,
    request_with_retry,
)

DEFAULT_BASE_URL = "https://down.mptext.top"
DOWNLOAD_PATH = "/api/public/v1/download"
SUPPORTED_FORMATS = {"auto", "html", "markdown", "text", "json"}
REQUEST_FORMATS = {"html", "markdown", "text", "json"}
_IMAGE_EXT_PATTERN = re.compile(r"\.(?:png|jpe?g|webp|gif|bmp|tiff?)(?:[?#].*)?$", re.IGNORECASE)
_URL_PATTERN = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_IMG_SRC_PATTERN = re.compile(r"<img\b[^>]*\bsrc=[\"'](?P<src>https?://[^\"']+)[\"']", re.IGNORECASE)
_SCRIPT_STYLE_PATTERN = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_BREAK_PATTERN = re.compile(r"</?(br|p|div|li|h[1-6])\b[^>]*>", re.IGNORECASE)
_TAG_PATTERN = re.compile(r"<[^>]+>")


class WechatBaseResp(TypedDict, total=False):
    ret: int
    err_msg: str


class WechatArticleJson(TypedDict, total=False):
    base_resp: WechatBaseResp


class WechatArticlePayload(TypedDict):
    provider: Literal["wechat"]
    input: str
    route: Literal["url"]
    warnings: list[str]
    format: str
    data: dict[str, Any]


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _validate_wechat_url(url: str) -> None:
    if not _is_http_url(url):
        raise AdapterInputError(
            message="wechat input must be a URL",
            provider="wechat",
            operation="validate_input",
            details={"input": url},
        )
    host = (urlparse(url).netloc or "").lower()
    if "mp.weixin.qq.com" not in host:
        raise AdapterInputError(
            message="wechat URL host is not supported",
            provider="wechat",
            operation="validate_input",
            details={"input": url},
        )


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


def _extract_content_text_from_json(data: dict[str, Any]) -> str:
    candidates: list[str] = []
    for key in ("content_noencode", "contentNoEncode", "articleInnerHtml", "content", "desc"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            candidates.append(value)

    best = max(candidates, key=len, default="")
    if not best:
        return ""

    text = html.unescape(best)
    text = _SCRIPT_STYLE_PATTERN.sub(" ", text)
    text = _BREAK_PATTERN.sub("\n", text)
    text = _TAG_PATTERN.sub(" ", text)
    text = text.replace("\r", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _looks_like_image_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    if "mmbiz.qpic.cn" in host:
        return True
    if "wx_fmt=" in url.lower():
        return True
    path = parsed.path or ""
    if _IMAGE_EXT_PATTERN.search(path):
        return True
    return False


def _dedupe_keep_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _extract_image_urls_from_json(data: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    for key in ("cdn_url", "cover", "cover_url"):
        value = data.get(key)
        if isinstance(value, str) and value.strip() and _looks_like_image_url(value.strip()):
            urls.append(value.strip())

    def _iter_strings(value: Any):
        if isinstance(value, str):
            yield value
            return
        if isinstance(value, dict):
            for item in value.values():
                yield from _iter_strings(item)
            return
        if isinstance(value, list):
            for item in value:
                yield from _iter_strings(item)

    for text in _iter_strings(data):
        content = text.strip()
        if not content:
            continue
        if _looks_like_image_url(content):
            urls.append(content)
        for match in _IMG_SRC_PATTERN.finditer(content):
            src = (match.group("src") or "").strip()
            if src and _looks_like_image_url(src):
                urls.append(src)
        for candidate in _URL_PATTERN.findall(content):
            candidate = candidate.strip()
            if candidate and _looks_like_image_url(candidate):
                urls.append(candidate)

    return _dedupe_keep_order(urls)


def _get_base_url(base_url: str | None = None) -> str:
    value = base_url or get_adapter_config("wechat", "base_url", DEFAULT_BASE_URL)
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
    _validate_wechat_url(url)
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

    if isinstance(content, dict):
        out_path.write_text(
            json.dumps(content, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        out_path.write_text(str(content), encoding="utf-8")
    return out_path


def get_wechat_article_payload(
    url: str,
    fmt: str = "json",
    base_url: str | None = None,
    timeout: int = 30,
) -> WechatArticlePayload:
    content = get_wechat_article_content(url=url, fmt=fmt, base_url=base_url, timeout=timeout)
    if isinstance(content, dict):
        final_format = "json"
        data: dict[str, Any] = dict(content)
        data["image_urls"] = _extract_image_urls_from_json(data)
        data["image_count"] = len(data["image_urls"])
        data["content_text"] = _extract_content_text_from_json(data)
    else:
        # fmt=auto may return html/text; wrap as json object for unified schema.
        final_format = "text" if fmt == "text" else ("markdown" if fmt == "markdown" else "html")
        data = {"content": content}
    return {
        "provider": "wechat",
        "input": url,
        "route": "url",
        "warnings": [],
        "format": final_format,
        "data": data,
    }
