from __future__ import annotations

import re
from typing import Any, Literal, TypedDict
from urllib.parse import urlparse

from adapters.common import (
    AdapterConfigError,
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


def _headers() -> dict[str, str]:
    headers = {"User-Agent": DEFAULT_USER_AGENT}
    cookie = get_env("BILI_COOKIE")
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


def _resolve_mid_or_self(mid_or_url: str | None) -> tuple[int, str]:
    raw = (mid_or_url or "").strip()
    if raw:
        return _resolve_mid_input(raw)

    cookie = get_env("BILI_COOKIE", "").strip()
    if not cookie:
        raise AdapterConfigError(
            message="Missing BILI_COOKIE. Set env var BILI_COOKIE or pass mid_or_url.",
            provider="bili",
            operation="resolve_author_input",
        )

    nav_data = _ensure_success(
        request_json(
            method="GET",
            url=NAV_API,
            provider="bili",
            operation="nav",
            headers=_headers(),
            timeout=15,
        ),
        operation="nav",
    )
    mid = nav_data.get("mid")
    if not isinstance(mid, int):
        raise AdapterResponseError(
            message="Missing mid in nav response",
            provider="bili",
            operation="nav",
            details={"response": nav_data},
        )
    return mid, f"https://space.bilibili.com/{mid}"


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


def _normalize_subtitle_url(url: str) -> str:
    if url.startswith("//"):
        return f"https:{url}"
    return url


def _normalized_subtitle_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip().lower()


def _is_ai_subtitle(item: dict[str, Any]) -> bool:
    lan = _normalized_subtitle_text(item.get("lan"))
    lan_doc = _normalized_subtitle_text(item.get("lan_doc"))
    return ("ai" in lan) or ("自动" in lan_doc) or ("ai" in lan_doc)


def _is_zh_subtitle(item: dict[str, Any]) -> bool:
    lan = _normalized_subtitle_text(item.get("lan"))
    lan_doc = _normalized_subtitle_text(item.get("lan_doc"))
    return lan.startswith("zh") or ("中文" in lan_doc)


def _subtitle_priority(
    item: dict[str, Any],
    *,
    prefer_lang: str | None,
    default_lan: str | None,
    default_lan_doc: str | None,
) -> tuple[int, int, int, int, int]:
    lan = item.get("lan")
    lan_doc = item.get("lan_doc")
    matched_prefer = int(bool(prefer_lang) and (prefer_lang in {lan, lan_doc}))
    matched_default = int(bool(default_lan or default_lan_doc) and (lan == default_lan or lan_doc == default_lan_doc))
    zh = int(_is_zh_subtitle(item))
    ai = int(_is_ai_subtitle(item))
    zh_non_ai = int(bool(zh) and not bool(ai))
    non_ai = int(not bool(ai))
    return (matched_prefer, zh_non_ai, matched_default, zh, non_ai)


def _subtitle_identity(item: dict[str, Any]) -> str:
    return "|".join(
        [
            str(item.get("lan") or ""),
            str(item.get("lan_doc") or ""),
            str(item.get("id") or ""),
            str(item.get("subtitle_url") or ""),
        ]
    )


def _subtitle_sort_key(
    item: dict[str, Any],
    *,
    prefer_lang: str | None,
    default_lan: str | None,
    default_lan_doc: str | None,
) -> tuple[int, int, int, int, int, str]:
    p0, p1, p2, p3, p4 = _subtitle_priority(
        item,
        prefer_lang=prefer_lang,
        default_lan=default_lan,
        default_lan_doc=default_lan_doc,
    )
    return (-p0, -p1, -p2, -p3, -p4, _subtitle_identity(item))


def _pick_subtitle_item(
    subtitle_meta: list[dict[str, Any]],
    subtitle_info: dict[str, Any],
    prefer_lang: str | None,
) -> dict[str, Any]:
    default_lan = subtitle_info.get("lan")
    default_lan_doc = subtitle_info.get("lan_doc")
    ordered = sorted(
        subtitle_meta,
        key=lambda item: _subtitle_sort_key(
            item,
            prefer_lang=prefer_lang,
            default_lan=default_lan,
            default_lan_doc=default_lan_doc,
        ),
    )
    return ordered[0]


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


def _pick_page(pages: list[dict[str, Any]], page_index: int) -> tuple[dict[str, Any], int]:
    if not pages:
        raise AdapterResponseError(
            message="No pages found for bvid",
            provider="bili",
            operation="view",
        )
    if page_index < 0 or page_index >= len(pages):
        raise AdapterInputError(
            message="page_index out of range",
            provider="bili",
            operation="pick_page",
            details={"page_index": page_index, "max_page_index": len(pages) - 1},
        )
    page = pages[page_index]
    cid = page.get("cid")
    if not isinstance(cid, int):
        raise AdapterResponseError(
            message="Missing cid in page data",
            provider="bili",
            operation="pick_page",
            details={"page": page},
        )
    return page, cid


def _fetch_player_data(bvid: str, aid: int | None, cid: int) -> dict[str, Any]:
    last_exc: Exception | None = None
    for player_api in (PLAYER_WBI_API, PLAYER_API):
        try:
            return _ensure_success(
                request_json(
                    method="GET",
                    url=player_api,
                    provider="bili",
                    operation="player_info",
                    params={"bvid": bvid, "aid": aid, "cid": cid},
                    headers=_headers(),
                    timeout=15,
                ),
                operation="player_info",
            )
        except AdapterError as exc:
            last_exc = exc
            continue
    raise AdapterResponseError(
        message="Failed to fetch player info",
        provider="bili",
        operation="player_info",
        details={"bvid": bvid, "aid": aid, "cid": cid, "error": str(last_exc)},
    ) from last_exc


def _normalize_subtitle_text_lines(segments: list[SubtitleSegment]) -> str:
    lines: list[str] = []
    for segment in segments:
        content = segment.get("content", "").strip()
        if not content:
            continue
        if lines and lines[-1] == content:
            continue
        lines.append(content)
    return "\n".join(lines)


def _build_subtitle_result(
    *,
    bvid: str,
    cid: int,
    page_index: int,
    player_data: dict[str, Any],
    prefer_lang: str | None,
) -> BiliSubtitleResult:
    subtitle_info = player_data.get("subtitle") or {}
    subtitle_meta = subtitle_info.get("subtitles") or []
    subtitle_meta = [item for item in subtitle_meta if (item or {}).get("subtitle_url")]
    if not subtitle_meta:
        return {
            "bvid": bvid,
            "cid": cid,
            "page_index": page_index,
            "language": None,
            "language_doc": None,
            "segments": [],
            "text": "",
        }

    chosen = _pick_subtitle_item(subtitle_meta, subtitle_info, prefer_lang)
    subtitle_url = _normalize_subtitle_url(chosen["subtitle_url"])
    if not subtitle_url:
        return {
            "bvid": bvid,
            "cid": cid,
            "page_index": page_index,
            "language": chosen.get("lan"),
            "language_doc": chosen.get("lan_doc"),
            "segments": [],
            "text": "",
        }

    subtitle_json = request_json(
        method="GET",
        url=subtitle_url,
        provider="bili",
        operation="subtitle_payload",
        headers=_headers(),
        timeout=15,
    )
    body = subtitle_json.get("body") or []
    segments = [
        {
            "from": segment.get("from"),
            "to": segment.get("to"),
            "content": segment.get("content", ""),
        }
        for segment in body
        if isinstance(segment, dict)
    ]
    text = _normalize_subtitle_text_lines(segments)
    return {
        "bvid": bvid,
        "cid": cid,
        "page_index": page_index,
        "language": chosen.get("lan"),
        "language_doc": chosen.get("lan_doc"),
        "segments": segments,
        "text": text,
    }


def _fetch_playurl_data(bvid: str, aid: int | None, cid: int) -> dict[str, Any]:
    last_exc: Exception | None = None
    for api in (PLAYURL_WBI_API, PLAYURL_API):
        try:
            return _ensure_success(
                request_json(
                    method="GET",
                    url=api,
                    provider="bili",
                    operation="playurl",
                    params={
                        "avid": aid,
                        "bvid": bvid,
                        "cid": cid,
                        "qn": 127,
                        "fnval": 4048,
                        "fnver": 0,
                        "fourk": 1,
                        "otype": "json",
                    },
                    headers=_headers(),
                    timeout=15,
                ),
                operation="playurl",
            )
        except AdapterError as exc:
            last_exc = exc
            continue
    raise AdapterResponseError(
        message="Failed to fetch playurl data",
        provider="bili",
        operation="playurl",
        details={"bvid": bvid, "aid": aid, "cid": cid, "error": str(last_exc)},
    ) from last_exc


def _stream_sort_key(item: BiliStreamItem) -> tuple[int, int, int, str]:
    type_rank = {"mixed": 0, "video": 1, "audio": 2}.get(item["stream_type"], 3)
    stream_id = item.get("stream_id")
    bandwidth = item.get("bandwidth")
    return (
        type_rank,
        -(bandwidth if isinstance(bandwidth, int) else -1),
        -(stream_id if isinstance(stream_id, int) else -1),
        item.get("url", ""),
    )


def _pick_direct_link(streams: list[BiliStreamItem], stream_type: Literal["video", "audio", "mixed"]) -> str | None:
    filtered = [item for item in streams if item.get("stream_type") == stream_type and item.get("url")]
    if not filtered:
        return None
    best = sorted(filtered, key=_stream_sort_key)[0]
    return best.get("url")


def _build_direct_links(streams: list[BiliStreamItem]) -> BiliDirectLinks:
    mixed = _pick_direct_link(streams, "mixed")
    video = _pick_direct_link(streams, "video")
    audio = _pick_direct_link(streams, "audio")
    return {
        "playback": mixed or video,
        "mixed": mixed,
        "video": video,
        "audio": audio,
    }


def _format_duration(seconds: int | None) -> str | None:
    if seconds is None or seconds < 0:
        return None
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _extract_stream_items(playurl_data: dict[str, Any]) -> list[BiliStreamItem]:
    streams: list[BiliStreamItem] = []

    dash = playurl_data.get("dash")
    if isinstance(dash, dict):
        for item in dash.get("video", []):
            if not isinstance(item, dict):
                continue
            url = item.get("baseUrl") or item.get("base_url")
            if not isinstance(url, str) or not url:
                continue
            backup = item.get("backupUrl") or item.get("backup_url") or []
            backup_urls = [x for x in backup if isinstance(x, str)]
            streams.append(
                {
                    "stream_type": "video",
                    "stream_id": item.get("id") if isinstance(item.get("id"), int) else None,
                    "codecs": item.get("codecs") if isinstance(item.get("codecs"), str) else None,
                    "bandwidth": item.get("bandwidth")
                    if isinstance(item.get("bandwidth"), int)
                    else None,
                    "mime_type": item.get("mimeType")
                    if isinstance(item.get("mimeType"), str)
                    else None,
                    "url": url,
                    "backup_urls": backup_urls,
                }
            )
        for item in dash.get("audio", []):
            if not isinstance(item, dict):
                continue
            url = item.get("baseUrl") or item.get("base_url")
            if not isinstance(url, str) or not url:
                continue
            backup = item.get("backupUrl") or item.get("backup_url") or []
            backup_urls = [x for x in backup if isinstance(x, str)]
            streams.append(
                {
                    "stream_type": "audio",
                    "stream_id": item.get("id") if isinstance(item.get("id"), int) else None,
                    "codecs": item.get("codecs") if isinstance(item.get("codecs"), str) else None,
                    "bandwidth": item.get("bandwidth")
                    if isinstance(item.get("bandwidth"), int)
                    else None,
                    "mime_type": item.get("mimeType")
                    if isinstance(item.get("mimeType"), str)
                    else None,
                    "url": url,
                    "backup_urls": backup_urls,
                }
            )

    durl = playurl_data.get("durl")
    if isinstance(durl, list):
        for item in durl:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not isinstance(url, str) or not url:
                continue
            backup = item.get("backup_url") or []
            backup_urls = [x for x in backup if isinstance(x, str)]
            streams.append(
                {
                    "stream_type": "mixed",
                    "stream_id": item.get("order") if isinstance(item.get("order"), int) else None,
                    "codecs": None,
                    "bandwidth": None,
                    "mime_type": None,
                    "url": url,
                    "backup_urls": backup_urls,
                }
            )
    return sorted(streams, key=_stream_sort_key)


def _build_up_homepage(owner: dict[str, Any]) -> str | None:
    mid = owner.get("mid")
    if isinstance(mid, int):
        return f"https://space.bilibili.com/{mid}"
    return None


def get_video_subtitle(
    video_url_or_bvid: str,
    page_index: int = 0,
    prefer_lang: str | None = None,
) -> BiliSubtitleResult:
    _, bvid, _ = _resolve_bvid_input(video_url_or_bvid)
    view_data = _fetch_view_data(bvid)
    pages = view_data.get("pages") or []
    _, cid = _pick_page(pages, page_index)
    aid = view_data.get("aid")
    player_data = _fetch_player_data(bvid, aid, cid)
    return _build_subtitle_result(
        bvid=bvid,
        cid=cid,
        page_index=page_index,
        player_data=player_data,
        prefer_lang=prefer_lang,
    )


def get_video_subtitle_text(
    video_url_or_bvid: str,
    page_index: int = 0,
    prefer_lang: str | None = None,
) -> str:
    data = get_video_subtitle(
        video_url_or_bvid=video_url_or_bvid,
        page_index=page_index,
        prefer_lang=prefer_lang,
    )
    return data["text"]


def get_video_payload(
    video_url_or_bvid: str,
    page_index: int = 0,
    prefer_lang: str | None = None,
) -> BiliVideoPayload:
    route, bvid, normalized_input = _resolve_bvid_input(video_url_or_bvid)
    view_data = _fetch_view_data(bvid)
    pages = view_data.get("pages") or []
    page, cid = _pick_page(pages, page_index)
    aid = view_data.get("aid")
    owner = view_data.get("owner") or {}
    video_page_url = normalized_input if route == "url" else _build_video_page_url(bvid, page_index)
    warnings: list[str] = []

    try:
        player_data = _fetch_player_data(bvid, aid, cid)
        subtitle = _build_subtitle_result(
            bvid=bvid,
            cid=cid,
            page_index=page_index,
            player_data=player_data,
            prefer_lang=prefer_lang,
        )
    except AdapterError as exc:
        warnings.append(str(exc))
        subtitle = {
            "bvid": bvid,
            "cid": cid,
            "page_index": page_index,
            "language": None,
            "language_doc": None,
            "segments": [],
            "text": "",
        }

    streams: list[BiliStreamItem] = []
    try:
        playurl_data = _fetch_playurl_data(bvid, aid, cid)
        streams = _extract_stream_items(playurl_data)
    except AdapterError as exc:
        warnings.append(str(exc))
    direct_links = _build_direct_links(streams)

    return {
        "provider": "bili",
        "input": video_url_or_bvid,
        "route": route,
        "warnings": warnings,
        "data": {
            "bvid": bvid,
            "aid": aid if isinstance(aid, int) else None,
            "cid": cid,
            "page_index": page_index,
            "page_part": page.get("part") if isinstance(page.get("part"), str) else "",
            "video_page_url": video_page_url,
            "title": view_data.get("title", ""),
            "description": view_data.get("desc", ""),
            "cover_url": _normalize_cover_url(view_data.get("pic")),
            "duration_seconds": view_data.get("duration")
            if isinstance(view_data.get("duration"), int)
            else None,
            "pubdate": view_data.get("pubdate") if isinstance(view_data.get("pubdate"), int) else None,
            "up_mid": owner.get("mid") if isinstance(owner.get("mid"), int) else None,
            "up_name": owner.get("name") if isinstance(owner.get("name"), str) else None,
            "up_homepage": _build_up_homepage(owner),
            "subtitle": subtitle,
            "streams": streams,
            "direct_links": direct_links,
        },
    }


def get_author_videos(
    mid_or_url: str,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    order: Literal["pubdate", "click", "stow"] = "pubdate",
) -> BiliAuthorVideosData:
    if page < 1:
        raise AdapterInputError(
            message="page must be >= 1",
            provider="bili",
            operation="get_author_videos",
            details={"page": page},
        )
    if page_size < 1 or page_size > 50:
        raise AdapterInputError(
            message="page_size must be between 1 and 50",
            provider="bili",
            operation="get_author_videos",
            details={"page_size": page_size},
        )

    mid, author_url = _resolve_mid_input(mid_or_url)
    response = request_json(
        method="GET",
        url=SPACE_VIDEO_API,
        provider="bili",
        operation="author_videos",
        params={
            "mid": mid,
            "pn": page,
            "ps": page_size,
            "keyword": keyword,
            "order": order,
            "order_avoided": "true",
            "platform": "web",
        },
        headers=_headers(),
        timeout=15,
    )

    videos: list[BiliAuthorVideoItem] = []
    total_count = 0
    source: Literal["arc_search", "medialist_fallback"] = "arc_search"

    if response.get("code") == 0:
        data = response.get("data", {})
        list_data = data.get("list") if isinstance(data, dict) else {}
        raw_videos = list_data.get("vlist") if isinstance(list_data, dict) else []
        for item in raw_videos or []:
            if not isinstance(item, dict):
                continue
            bvid = item.get("bvid") if isinstance(item.get("bvid"), str) else None
            aid = item.get("aid") if isinstance(item.get("aid"), int) else None
            video_url = None
            if bvid:
                video_url = _build_video_page_url(bvid, page_index=0)
            elif aid is not None:
                video_url = f"https://www.bilibili.com/video/av{aid}"
            videos.append(
                {
                    "bvid": bvid,
                    "aid": aid,
                    "title": item.get("title") if isinstance(item.get("title"), str) else "",
                    "description": item.get("description")
                    if isinstance(item.get("description"), str)
                    else "",
                    "cover_url": _normalize_cover_url(item.get("pic")),
                    "video_url": video_url,
                    "duration": item.get("length") if isinstance(item.get("length"), str) else None,
                    "publish_ts": item.get("created") if isinstance(item.get("created"), int) else None,
                    "play": item.get("play") if isinstance(item.get("play"), int) else None,
                    "danmaku": item.get("video_review")
                    if isinstance(item.get("video_review"), int)
                    else None,
                }
            )
        page_info = data.get("page") if isinstance(data, dict) and isinstance(data.get("page"), dict) else {}
        total_count = page_info.get("count") if isinstance(page_info.get("count"), int) else len(videos)
    elif response.get("code") == -799:
        if page != 1:
            raise AdapterResponseError(
                message="Bilibili author API is throttled; fallback only supports page=1",
                provider="bili",
                operation="author_videos",
                details={"mid": mid, "page": page, "response": response},
            )
        fallback = _ensure_success(
            request_json(
                method="GET",
                url=MEDIA_LIST_API,
                provider="bili",
                operation="author_videos_fallback",
                params={
                    "mobi_app": "web",
                    "type": 1,
                    "biz_id": mid,
                    "otype": 2,
                    "ps": page_size,
                    "direction": "false",
                    "desc": "true",
                    "sort_field": 1,
                    "tid": 0,
                    "with_current": "false",
                },
                headers=_headers(),
                timeout=15,
            ),
            operation="author_videos_fallback",
        )
        source = "medialist_fallback"
        raw_media_list = fallback.get("media_list") if isinstance(fallback.get("media_list"), list) else []
        for item in raw_media_list:
            if not isinstance(item, dict):
                continue
            bvid = item.get("bv_id") if isinstance(item.get("bv_id"), str) else None
            video_url = (
                _build_video_page_url(bvid, page_index=0)
                if bvid
                else (item.get("link") if isinstance(item.get("link"), str) else None)
            )
            duration_seconds = item.get("duration") if isinstance(item.get("duration"), int) else None
            cnt_info = item.get("cnt_info") if isinstance(item.get("cnt_info"), dict) else {}
            videos.append(
                {
                    "bvid": bvid,
                    "aid": None,
                    "title": item.get("title") if isinstance(item.get("title"), str) else "",
                    "description": item.get("intro") if isinstance(item.get("intro"), str) else "",
                    "cover_url": _normalize_cover_url(item.get("cover")),
                    "video_url": video_url,
                    "duration": _format_duration(duration_seconds),
                    "publish_ts": item.get("pubtime") if isinstance(item.get("pubtime"), int) else None,
                    "play": cnt_info.get("play") if isinstance(cnt_info.get("play"), int) else None,
                    "danmaku": cnt_info.get("danmaku")
                    if isinstance(cnt_info.get("danmaku"), int)
                    else None,
                }
            )
        total_count = fallback.get("total_count") if isinstance(fallback.get("total_count"), int) else len(videos)
    else:
        raise AdapterResponseError(
            message="Bilibili API returned non-zero code",
            provider="bili",
            operation="author_videos",
            details={"response": response},
        )

    total_pages = (total_count + page_size - 1) // page_size if page_size > 0 else 1

    return {
        "mid": mid,
        "author_url": author_url,
        "page": page,
        "page_size": page_size,
        "total_count": total_count,
        "total_pages": total_pages,
        "source": source,
        "videos": videos,
    }


def get_author_videos_payload(
    mid_or_url: str,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    order: Literal["pubdate", "click", "stow"] = "pubdate",
) -> BiliAuthorVideosPayload:
    return {
        "provider": "bili",
        "input": mid_or_url,
        "route": "author",
        "warnings": [],
        "data": get_author_videos(
            mid_or_url=mid_or_url,
            page=page,
            page_size=page_size,
            keyword=keyword,
            order=order,
        ),
    }


def get_favorite_folders(mid_or_url: str | None = None) -> BiliFavoriteFoldersData:
    mid, author_url = _resolve_mid_or_self(mid_or_url)
    data = _ensure_success(
        request_json(
            method="GET",
            url=FAVORITE_FOLDER_API,
            provider="bili",
            operation="favorite_folders",
            params={"up_mid": mid, "type": 2, "web_location": "333.1387"},
            headers=_headers(),
            timeout=15,
        ),
        operation="favorite_folders",
    )
    raw_folders = data.get("list") if isinstance(data.get("list"), list) else []
    folders: list[BiliFavoriteFolderItem] = []
    for item in raw_folders:
        if not isinstance(item, dict):
            continue
        media_id = item.get("id")
        if not isinstance(media_id, int):
            continue
        folders.append(
            {
                "media_id": media_id,
                "title": item.get("title") if isinstance(item.get("title"), str) else "",
                "intro": item.get("intro") if isinstance(item.get("intro"), str) else "",
                "cover_url": _normalize_cover_url(item.get("cover")),
                "media_count": item.get("media_count") if isinstance(item.get("media_count"), int) else None,
                "view_count": item.get("cnt_info", {}).get("play")
                if isinstance(item.get("cnt_info"), dict) and isinstance(item.get("cnt_info", {}).get("play"), int)
                else None,
                "favorite_state": item.get("fav_state") if isinstance(item.get("fav_state"), int) else None,
            }
        )
    return {
        "mid": mid,
        "author_url": author_url,
        "count": len(folders),
        "folders": folders,
    }


def get_favorite_folders_payload(mid_or_url: str | None = None) -> BiliFavoriteFoldersPayload:
    return {
        "provider": "bili",
        "input": (mid_or_url or "").strip() or "self",
        "route": "favorite_folders",
        "warnings": [],
        "data": get_favorite_folders(mid_or_url=mid_or_url),
    }


def get_favorite_folder_content(
    media_id: int,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    order: Literal["mtime", "view", "pubtime"] = "mtime",
    tid: int = 0,
) -> BiliFavoriteContentData:
    if media_id < 1:
        raise AdapterInputError(
            message="media_id must be >= 1",
            provider="bili",
            operation="favorite_content",
            details={"media_id": media_id},
        )
    if page < 1:
        raise AdapterInputError(
            message="page must be >= 1",
            provider="bili",
            operation="favorite_content",
            details={"page": page},
        )
    if page_size < 1 or page_size > 50:
        raise AdapterInputError(
            message="page_size must be between 1 and 50",
            provider="bili",
            operation="favorite_content",
            details={"page_size": page_size},
        )
    if tid < 0:
        raise AdapterInputError(
            message="tid must be >= 0",
            provider="bili",
            operation="favorite_content",
            details={"tid": tid},
        )

    params: dict[str, Any] = {
        "media_id": media_id,
        "pn": page,
        "ps": page_size,
        "order": order,
        "tid": tid,
        "type": 0,
        "platform": "web",
        "web_location": "333.1387",
    }
    if keyword:
        params["keyword"] = keyword

    data = _ensure_success(
        request_json(
            method="GET",
            url=FAVORITE_CONTENT_API,
            provider="bili",
            operation="favorite_content",
            params=params,
            headers=_headers(),
            timeout=15,
        ),
        operation="favorite_content",
    )
    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    raw_medias = data.get("medias") if isinstance(data.get("medias"), list) else []
    items: list[BiliFavoriteVideoItem] = []
    for item in raw_medias:
        if not isinstance(item, dict):
            continue
        bvid = item.get("bvid") if isinstance(item.get("bvid"), str) else None
        aid = item.get("id") if isinstance(item.get("id"), int) else None
        video_url = (
            _build_video_page_url(bvid, page_index=0)
            if bvid
            else (f"https://www.bilibili.com/video/av{aid}" if aid is not None else None)
        )
        upper = item.get("upper") if isinstance(item.get("upper"), dict) else {}
        items.append(
            {
                "bvid": bvid,
                "aid": aid,
                "title": item.get("title") if isinstance(item.get("title"), str) else "",
                "intro": item.get("intro") if isinstance(item.get("intro"), str) else "",
                "cover_url": _normalize_cover_url(item.get("cover")),
                "video_url": video_url,
                "duration": item.get("duration") if isinstance(item.get("duration"), int) else None,
                "publish_ts": item.get("pubtime") if isinstance(item.get("pubtime"), int) else None,
                "favorite_ts": item.get("fav_time") if isinstance(item.get("fav_time"), int) else None,
                "upper_mid": upper.get("mid") if isinstance(upper.get("mid"), int) else None,
                "upper_name": upper.get("name") if isinstance(upper.get("name"), str) else None,
            }
        )

    total_count = data.get("count") if isinstance(data.get("count"), int) else len(items)
    total_pages = (total_count + page_size - 1) // page_size if page_size > 0 else 1
    return {
        "media_id": media_id,
        "title": info.get("title") if isinstance(info.get("title"), str) else "",
        "intro": info.get("intro") if isinstance(info.get("intro"), str) else "",
        "page": page,
        "page_size": page_size,
        "total_count": total_count,
        "total_pages": total_pages,
        "items": items,
    }


def get_favorite_folder_content_payload(
    media_id: int,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    order: Literal["mtime", "view", "pubtime"] = "mtime",
    tid: int = 0,
) -> BiliFavoriteContentPayload:
    return {
        "provider": "bili",
        "input": str(media_id),
        "route": "favorite_content",
        "warnings": [],
        "data": get_favorite_folder_content(
            media_id=media_id,
            page=page,
            page_size=page_size,
            keyword=keyword,
            order=order,
            tid=tid,
        ),
    }
