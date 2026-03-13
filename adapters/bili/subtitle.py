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
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
_BVID_PATTERN = re.compile(r"BV[a-zA-Z0-9]{10}")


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
            "cover_url": view_data.get("pic"),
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
