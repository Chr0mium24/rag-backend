from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse

from adapters.bili import get_author_videos_payload, get_video_payload
from adapters.jina import get_jina_url_payload
from adapters.ocr import ocr_text_from_url
from adapters.wechat import get_wechat_article_payload
from adapters.xhs import get_xhs_note_payload, get_xhs_user_notes_payload
from app.schemas import AppSuccessPayload, ProviderKind

AUTHOR_BILI_PAGE_SIZE = 50
AUTHOR_XHS_LIMIT = 100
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


@dataclass(frozen=True)
class InputProcessor:
    provider: ProviderKind
    route: str
    matches: Callable[[str], bool]
    process: Callable[[str], AppSuccessPayload]


def is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def looks_like_image_url(value: str) -> bool:
    parsed = urlparse(value)
    path = (parsed.path or "").lower()
    if path.endswith(IMAGE_SUFFIXES):
        return True
    host = (parsed.netloc or "").lower()
    return "xhscdn.com" in host


def is_bili_author_url(value: str) -> bool:
    parsed = urlparse(value)
    host = (parsed.netloc or "").lower()
    if "space.bilibili.com" in host:
        return True
    return "/space/" in (parsed.path or "")


def is_xhs_user_url(value: str) -> bool:
    parsed = urlparse(value)
    path = (parsed.path or "").strip("/")
    return "/user/profile/" in f"/{path}/"


def _host(value: str) -> str:
    return (urlparse(value).netloc or "").lower()


def _payload_success(
    *,
    provider: ProviderKind,
    input_text: str,
    payload: dict,
    default_route: str,
) -> AppSuccessPayload:
    return {
        "ok": True,
        "provider": provider,
        "input": input_text,
        "route": payload.get("route", default_route),
        "warnings": list(payload.get("warnings", [])),
        "data": dict(payload["data"]),
    }


def process_bili_author(raw: str) -> AppSuccessPayload:
    payload = get_author_videos_payload(raw, page_size=AUTHOR_BILI_PAGE_SIZE)
    return _payload_success(provider="bili", input_text=raw, payload=payload, default_route="author")


def process_bili_video(raw: str) -> AppSuccessPayload:
    payload = get_video_payload(raw)
    return _payload_success(provider="bili", input_text=raw, payload=payload, default_route="url")


def process_xhs_author(raw: str) -> AppSuccessPayload:
    payload = get_xhs_user_notes_payload(raw, limit=AUTHOR_XHS_LIMIT)
    return _payload_success(provider="xhs", input_text=raw, payload=payload, default_route="author")


def process_xhs_note(raw: str) -> AppSuccessPayload:
    from app.router import handle_xhs_with_image_ocr

    return handle_xhs_with_image_ocr(raw)


def process_wechat_article(raw: str) -> AppSuccessPayload:
    payload = get_wechat_article_payload(raw, fmt="json")
    return _payload_success(provider="wechat", input_text=raw, payload=payload, default_route="url")


def process_ocr_url(raw: str) -> AppSuccessPayload:
    return {
        "ok": True,
        "provider": "ocr",
        "input": raw,
        "route": "url",
        "warnings": [],
        "data": {"text": ocr_text_from_url(raw)},
    }


def process_jina_url(raw: str) -> AppSuccessPayload:
    payload = get_jina_url_payload(raw)
    return _payload_success(provider="jina", input_text=raw, payload=payload, default_route="url")


def build_processors(bvid_pattern) -> tuple[list[InputProcessor], list[InputProcessor]]:
    url_processors = [
        InputProcessor(
            provider="bili",
            route="author",
            matches=lambda raw: is_http_url(raw) and ("bilibili.com" in _host(raw) or "b23.tv" in _host(raw)) and is_bili_author_url(raw),
            process=process_bili_author,
        ),
        InputProcessor(
            provider="bili",
            route="url",
            matches=lambda raw: is_http_url(raw) and ("bilibili.com" in _host(raw) or "b23.tv" in _host(raw)),
            process=process_bili_video,
        ),
        InputProcessor(
            provider="xhs",
            route="author",
            matches=lambda raw: is_http_url(raw) and ("xiaohongshu.com" in _host(raw) or "xhslink.com" in _host(raw)) and is_xhs_user_url(raw),
            process=process_xhs_author,
        ),
        InputProcessor(
            provider="xhs",
            route="url",
            matches=lambda raw: is_http_url(raw) and ("xiaohongshu.com" in _host(raw) or "xhslink.com" in _host(raw)),
            process=process_xhs_note,
        ),
        InputProcessor(
            provider="wechat",
            route="url",
            matches=lambda raw: is_http_url(raw) and "mp.weixin.qq.com" in _host(raw),
            process=process_wechat_article,
        ),
        InputProcessor(
            provider="ocr",
            route="url",
            matches=lambda raw: is_http_url(raw) and looks_like_image_url(raw),
            process=process_ocr_url,
        ),
        InputProcessor(
            provider="jina",
            route="url",
            matches=is_http_url,
            process=process_jina_url,
        ),
    ]
    text_processors = [
        InputProcessor(
            provider="bili",
            route="bvid",
            matches=lambda raw: bool(bvid_pattern.fullmatch(raw)),
            process=process_bili_video,
        )
    ]
    return url_processors, text_processors
