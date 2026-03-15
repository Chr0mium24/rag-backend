from __future__ import annotations

from io import BytesIO
import re
from typing import Any
from urllib.parse import urlparse

import adapters
from adapters.common.errors import AdapterError, AdapterInputError

from app.schemas import (
    AppErrorPayload,
    AppFailurePayload,
    AppResult,
    AppSuccessPayload,
    OCRImageItem,
    ProviderKind,
    ProviderOrUnknown,
)

BVID_PATTERN = re.compile(r"^BV[a-zA-Z0-9]{10}$")
IMAGE_SUFFIXES = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
)
AUTHOR_BILI_PAGE_SIZE = 50
AUTHOR_XHS_LIMIT = 100


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _looks_like_image_url(value: str) -> bool:
    parsed = urlparse(value)
    path = (parsed.path or "").lower()
    if path.endswith(IMAGE_SUFFIXES):
        return True
    host = (parsed.netloc or "").lower()
    if "xhscdn.com" in host:
        return True
    return False


def _is_bili_author_url(value: str) -> bool:
    parsed = urlparse(value)
    host = (parsed.netloc or "").lower()
    if "space.bilibili.com" in host:
        return True
    path = parsed.path or ""
    return "/space/" in path


def _is_xhs_user_url(value: str) -> bool:
    parsed = urlparse(value)
    path = (parsed.path or "").strip("/")
    return "/user/profile/" in f"/{path}/"


def _guess_route(raw: str) -> tuple[ProviderOrUnknown, str]:
    if _is_http_url(raw):
        host = (urlparse(raw).netloc or "").lower()
        if "bilibili.com" in host or "b23.tv" in host:
            return "bili", "author" if _is_bili_author_url(raw) else "url"
        if "xiaohongshu.com" in host or "xhslink.com" in host:
            return "xhs", "author" if _is_xhs_user_url(raw) else "url"
        if "mp.weixin.qq.com" in host:
            return "wechat", "url"
        if _looks_like_image_url(raw):
            return "ocr", "url"
        return "jina", "url"
    if BVID_PATTERN.fullmatch(raw):
        return "bili", "bvid"
    return "unknown", "text"


def _adapter_error_payload(exc: Exception) -> AppErrorPayload:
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


def _success(
    *,
    provider: ProviderKind,
    input_text: str,
    route: str,
    data: dict[str, Any],
    warnings: list[str] | None = None,
) -> AppSuccessPayload:
    return {
        "ok": True,
        "provider": provider,
        "input": input_text,
        "route": route,
        "warnings": warnings or [],
        "data": data,
    }


def _failure(
    *,
    provider: ProviderOrUnknown,
    input_text: str,
    route: str,
    exc: Exception,
    warnings: list[str] | None = None,
) -> AppFailurePayload:
    return {
        "ok": False,
        "provider": provider,
        "input": input_text,
        "route": route,
        "warnings": warnings or [],
        "error": _adapter_error_payload(exc),
    }


def _handle_xhs_with_image_ocr(raw: str) -> AppSuccessPayload:
    payload = adapters.get_xhs_note_payload(raw)
    data = dict(payload["data"])
    warnings = list(payload.get("warnings", []))
    image_ocr_items: list[OCRImageItem] = []
    text_parts: list[str] = []

    for image_url in data.get("image_urls", []):
        if not isinstance(image_url, str) or not image_url.strip():
            continue
        try:
            ocr_text = adapters.ocr_text_from_url(image_url)
            image_ocr_items.append({"url": image_url, "ok": True, "text": ocr_text})
            if ocr_text:
                text_parts.append(ocr_text)
        except Exception as exc:  # noqa: BLE001
            warnings.append(str(exc))
            image_ocr_items.append(
                {
                    "url": image_url,
                    "ok": False,
                    "text": "",
                    "error": _adapter_error_payload(exc),
                }
            )

    data["image_ocr"] = image_ocr_items
    data["image_ocr_total_count"] = len(image_ocr_items)
    data["image_ocr_success_count"] = sum(1 for item in image_ocr_items if item.get("ok"))
    data["image_ocr_text"] = "\n".join(part for part in text_parts if part)
    return _success(
        provider="xhs",
        input_text=raw,
        route=payload.get("route", "url"),
        data=data,
        warnings=warnings,
    )


def process_text(text: str) -> AppResult:
    raw = text.strip()
    guessed_provider, guessed_route = _guess_route(raw)

    if not raw:
        exc = AdapterInputError(
            message="Input text is empty.",
            provider="app",
            operation="process_text",
        )
        return _failure(
            provider="unknown",
            input_text=text,
            route="text",
            exc=exc,
        )

    try:
        if _is_http_url(raw):
            host = (urlparse(raw).netloc or "").lower()
            if "bilibili.com" in host or "b23.tv" in host:
                payload = (
                    adapters.get_author_videos_payload(raw, page_size=AUTHOR_BILI_PAGE_SIZE)
                    if _is_bili_author_url(raw)
                    else adapters.get_video_payload(raw)
                )
                return _success(
                    provider="bili",
                    input_text=raw,
                    route=payload.get("route", "url"),
                    data=dict(payload["data"]),
                    warnings=list(payload.get("warnings", [])),
                )
            if "xiaohongshu.com" in host or "xhslink.com" in host:
                if _is_xhs_user_url(raw):
                    payload = adapters.get_xhs_user_notes_payload(raw, limit=AUTHOR_XHS_LIMIT)
                    return _success(
                        provider="xhs",
                        input_text=raw,
                        route=payload.get("route", "author"),
                        data=dict(payload["data"]),
                        warnings=list(payload.get("warnings", [])),
                    )
                return _handle_xhs_with_image_ocr(raw)
            if "mp.weixin.qq.com" in host:
                payload = adapters.get_wechat_article_payload(raw, fmt="json")
                return _success(
                    provider="wechat",
                    input_text=raw,
                    route=payload.get("route", "url"),
                    data=dict(payload["data"]),
                    warnings=list(payload.get("warnings", [])),
                )
            if _looks_like_image_url(raw):
                ocr_text = adapters.ocr_text_from_url(raw)
                return _success(
                    provider="ocr",
                    input_text=raw,
                    route="url",
                    data={"text": ocr_text},
                )
            payload = adapters.get_jina_url_payload(raw)
            return _success(
                provider="jina",
                input_text=raw,
                route=payload.get("route", "url"),
                data=dict(payload["data"]),
                warnings=list(payload.get("warnings", [])),
            )

        if BVID_PATTERN.fullmatch(raw):
            payload = adapters.get_video_payload(raw)
            return _success(
                provider="bili",
                input_text=raw,
                route=payload.get("route", "bvid"),
                data=dict(payload["data"]),
                warnings=list(payload.get("warnings", [])),
            )

        raise AdapterInputError(
            message="Unsupported text input.",
            provider="app",
            operation="process_text",
            details={
                "hint": (
                    "expect bilibili video/bvid/space url, "
                    "xhs note/user url, wechat url, image url, or generic http/https url"
                ),
            },
        )
    except Exception as exc:  # noqa: BLE001
        return _failure(
            provider=guessed_provider,
            input_text=raw,
            route=guessed_route,
            exc=exc,
        )


def process_texts(texts: list[str]) -> list[AppResult]:
    return [process_text(item) for item in texts]


def process_file(file_name: str, file_bytes: bytes) -> AppResult:
    name = (file_name or "").strip() or "upload.bin"
    if not file_bytes:
        exc = AdapterInputError(
            message="Uploaded file is empty.",
            provider="app",
            operation="process_file",
            details={"file_name": name},
        )
        return _failure(
            provider="ocr",
            input_text=name,
            route="file",
            exc=exc,
        )

    try:
        text = adapters.ocr_text_from_file(BytesIO(file_bytes))
        return _success(
            provider="ocr",
            input_text=name,
            route="file",
            data={"file_name": name, "text": text},
        )
    except Exception as exc:  # noqa: BLE001
        return _failure(
            provider="ocr",
            input_text=name,
            route="file",
            exc=exc,
        )
