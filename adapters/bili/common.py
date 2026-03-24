from __future__ import annotations

import re
from typing import Any, Literal, TypedDict
from urllib.parse import urlparse

from adapters.common import (
    AdapterError,
    AdapterInputError,
    AdapterResponseError,
    get_env,
    request_json,
    request_with_retry,
)

VIEW_API = "https://api.bilibili.com/x/web-interface/view"
PLAYER_WBI_API = "https://api.bilibili.com/x/player/wbi/v2"
PLAYER_API = "https://api.bilibili.com/x/player/v2"
PLAYURL_WBI_API = "https://api.bilibili.com/x/player/wbi/playurl"
PLAYURL_API = "https://api.bilibili.com/x/player/playurl"
SPACE_VIDEO_API = "https://api.bilibili.com/x/space/arc/search"
MEDIA_LIST_API = "https://api.bilibili.com/x/v2/medialist/resource/list"
NAV_API = "https://api.bilibili.com/x/web-interface/nav"
FAVORITE_FOLDER_API = "https://api.bilibili.com/x/v3/fav/folder/created/list-all"
FAVORITE_CONTENT_API = "https://api.bilibili.com/x/v3/fav/resource/list"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
_BVID_PATTERN = re.compile(r"BV[a-zA-Z0-9]{10}")
_MID_PATTERN = re.compile(r"^\d{3,20}$")


SubtitleSegment = TypedDict(
    "SubtitleSegment",
    {
        "from": float | None,
        "to": float | None,
        "content": str,
    },
)


class BiliSubtitleResult(TypedDict):
    bvid: str
    cid: int
    page_index: int
    language: str | None
    language_doc: str | None
    segments: list[SubtitleSegment]
    text: str


class BiliStreamItem(TypedDict):
    stream_type: Literal["video", "audio", "mixed"]
    stream_id: int | None
    codecs: str | None
    bandwidth: int | None
    mime_type: str | None
    url: str
    backup_urls: list[str]


class BiliDirectLinks(TypedDict):
    playback: str | None
    mixed: str | None
    video: str | None
    audio: str | None


class BiliVideoPayloadData(TypedDict):
    bvid: str
    aid: int | None
    cid: int
    page_index: int
    page_part: str
    video_page_url: str
    title: str
    description: str
    cover_url: str | None
    duration_seconds: int | None
    pubdate: int | None
    up_mid: int | None
    up_name: str | None
    up_homepage: str | None
    subtitle: BiliSubtitleResult
    streams: list[BiliStreamItem]
    direct_links: BiliDirectLinks


class BiliVideoPayload(TypedDict):
    provider: Literal["bili"]
    input: str
    route: Literal["url", "bvid"]
    warnings: list[str]
    data: BiliVideoPayloadData


class BiliAuthorVideoItem(TypedDict):
    bvid: str | None
    aid: int | None
    title: str
    description: str
    cover_url: str | None
    video_url: str | None
    duration: str | None
    publish_ts: int | None
    play: int | None
    danmaku: int | None


class BiliAuthorVideosData(TypedDict):
    mid: int
    author_url: str
    page: int
    page_size: int
    total_count: int
    total_pages: int
    source: Literal["arc_search", "medialist_fallback"]
    videos: list[BiliAuthorVideoItem]


class BiliAuthorVideosPayload(TypedDict):
    provider: Literal["bili"]
    input: str
    route: Literal["author"]
    warnings: list[str]
    data: BiliAuthorVideosData


class BiliFavoriteFolderItem(TypedDict):
    media_id: int
    title: str
    intro: str
    cover_url: str | None
    media_count: int | None
    view_count: int | None
    favorite_state: int | None


class BiliFavoriteFoldersData(TypedDict):
    mid: int
    author_url: str
    count: int
    folders: list[BiliFavoriteFolderItem]


class BiliFavoriteFoldersPayload(TypedDict):
    provider: Literal["bili"]
    input: str
    route: Literal["favorite_folders"]
    warnings: list[str]
    data: BiliFavoriteFoldersData


class BiliFavoriteVideoItem(TypedDict):
    bvid: str | None
    aid: int | None
    title: str
    intro: str
    cover_url: str | None
    video_url: str | None
    duration: int | None
    publish_ts: int | None
    favorite_ts: int | None
    upper_mid: int | None
    upper_name: str | None


class BiliFavoriteContentData(TypedDict):
    media_id: int
    title: str
    intro: str
    page: int
    page_size: int
    total_count: int
    total_pages: int
    items: list[BiliFavoriteVideoItem]


class BiliFavoriteContentPayload(TypedDict):
    provider: Literal["bili"]
    input: str
    route: Literal["favorite_content"]
    warnings: list[str]
    data: BiliFavoriteContentData


class BiliCookieValidationResult(TypedDict, total=False):
    provider: Literal["bili"]
    configured: bool
    valid: bool
    status: Literal["missing", "valid", "invalid", "error"]
    detail: str
    account: dict[str, Any]
    code: int | None
    is_login: bool | None


def _headers(cookie_str: str | None = None) -> dict[str, str]:
    headers = {"User-Agent": DEFAULT_USER_AGENT}
    cookie = (cookie_str or get_env("BILI_COOKIE") or "").strip()
    if cookie:
        headers["Cookie"] = cookie
    return headers


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _extract_bvid_from_text(value: str) -> str | None:
    match = _BVID_PATTERN.search(value)
    if not match:
        return None
    return match.group(0)


def _normalize_cover_url(url: Any) -> str | None:
    if not isinstance(url, str) or not url:
        return None
    if url.startswith("//"):
        return f"https:{url}"
    return url


def _extract_mid_from_space_url(url: str) -> int | None:
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    segments = [segment for segment in (parsed.path or "").split("/") if segment]
    if "space.bilibili.com" in host:
        if not segments:
            return None
        candidate = segments[0]
        if not _MID_PATTERN.fullmatch(candidate):
            return None
        return int(candidate)

    if "bilibili.com" in host and len(segments) >= 2 and segments[0] == "space":
        candidate = segments[1]
        if _MID_PATTERN.fullmatch(candidate):
            return int(candidate)
    return None


def _resolve_mid_input(mid_or_url: str) -> tuple[int, str]:
    raw = mid_or_url.strip()
    if _is_http_url(raw):
        mid = _extract_mid_from_space_url(raw)
        if mid is None:
            raise AdapterInputError(
                message="Could not parse author mid from URL input",
                provider="bili",
                operation="resolve_author_input",
                details={"input": mid_or_url},
            )
        return mid, f"https://space.bilibili.com/{mid}"
    if _MID_PATTERN.fullmatch(raw):
        mid = int(raw)
        return mid, f"https://space.bilibili.com/{mid}"
    raise AdapterInputError(
        message="Unsupported bili author input. Expect space URL or numeric mid.",
        provider="bili",
        operation="resolve_author_input",
        details={"input": mid_or_url},
    )


def _build_video_page_url(bvid: str, page_index: int) -> str:
    return f"https://www.bilibili.com/video/{bvid}?p={page_index + 1}"


def _resolve_bvid_input(video_url_or_bvid: str) -> tuple[Literal["url", "bvid"], str, str]:
    raw = video_url_or_bvid.strip()
    if _is_http_url(raw):
        bvid = _extract_bvid_from_text(raw)
        normalized_url = raw
        if not bvid and "b23.tv" in (urlparse(raw).netloc or ""):
            response = request_with_retry(
                method="GET",
                url=raw,
                provider="bili",
                operation="resolve_short_url",
                headers=_headers(),
                timeout=12,
                retries=1,
            )
            normalized_url = response.url or raw
            bvid = _extract_bvid_from_text(normalized_url)
        if not bvid:
            raise AdapterInputError(
                message="Could not parse bvid from URL input",
                provider="bili",
                operation="resolve_input",
                details={"input": video_url_or_bvid},
            )
        return "url", bvid, normalized_url

    if re.fullmatch(r"BV[a-zA-Z0-9]{10}", raw):
        return "bvid", raw, _build_video_page_url(raw, page_index=0)

    raise AdapterInputError(
        message="Unsupported bili input. Expect a URL or BV id.",
        provider="bili",
        operation="resolve_input",
        details={"input": video_url_or_bvid},
    )


def _ensure_success(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if data.get("code") != 0:
        raise AdapterResponseError(
            message="Bilibili API returned non-zero code",
            provider="bili",
            operation=operation,
            details={"response": data},
        )
    return data.get("data", {})


def _fetch_view_data(bvid: str) -> dict[str, Any]:
    return _ensure_success(
        request_json(
            method="GET",
            url=VIEW_API,
            provider="bili",
            operation="view",
            params={"bvid": bvid},
            headers=_headers(),
            timeout=15,
        ),
        operation="view",
    )


def _build_up_homepage(owner: dict[str, Any]) -> str | None:
    mid = owner.get("mid")
    if isinstance(mid, int):
        return f"https://space.bilibili.com/{mid}"
    return None


def _format_duration(seconds: int | None) -> str | None:
    if seconds is None or seconds < 0:
        return None
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
