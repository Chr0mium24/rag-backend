from __future__ import annotations

import re
from typing import Any, TypedDict

from adapters.common import (
    AdapterError,
    AdapterInputError,
    AdapterResponseError,
    get_env,
    request_json,
)

VIEW_API = "https://api.bilibili.com/x/web-interface/view"
PLAYER_WBI_API = "https://api.bilibili.com/x/player/wbi/v2"
PLAYER_API = "https://api.bilibili.com/x/player/v2"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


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


def _headers() -> dict[str, str]:
    headers = {"User-Agent": DEFAULT_USER_AGENT}
    cookie = get_env("BILI_COOKIE")
    if cookie:
        headers["Cookie"] = cookie
    return headers


def _extract_bvid(video_url_or_bvid: str) -> str:
    if re.fullmatch(r"BV[a-zA-Z0-9]{10}", video_url_or_bvid):
        return video_url_or_bvid

    match = re.search(r"(BV[a-zA-Z0-9]{10})", video_url_or_bvid)
    if not match:
        raise AdapterInputError(
            message="Could not parse bvid from input",
            provider="bili",
            operation="extract_bvid",
            details={"input": video_url_or_bvid},
        )
    return match.group(1)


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


def _pick_subtitle_item(
    subtitle_meta: list[dict[str, Any]],
    subtitle_info: dict[str, Any],
    prefer_lang: str | None,
) -> dict[str, Any]:
    if prefer_lang:
        for item in subtitle_meta:
            if prefer_lang in {item.get("lan"), item.get("lan_doc")}:
                return item

    default_lan = subtitle_info.get("lan")
    default_lan_doc = subtitle_info.get("lan_doc")
    if default_lan or default_lan_doc:
        for item in subtitle_meta:
            if item.get("lan") == default_lan or item.get("lan_doc") == default_lan_doc:
                return item

    return subtitle_meta[0]


def get_video_subtitle(
    video_url_or_bvid: str,
    page_index: int = 0,
    prefer_lang: str | None = None,
) -> BiliSubtitleResult:
    bvid = _extract_bvid(video_url_or_bvid)

    view_data = _ensure_success(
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
    pages = view_data.get("pages") or []
    if not pages:
        raise AdapterResponseError(
            message="No pages found for bvid",
            provider="bili",
            operation="view",
            details={"bvid": bvid},
        )
    if page_index < 0 or page_index >= len(pages):
        raise AdapterInputError(
            message="page_index out of range",
            provider="bili",
            operation="get_video_subtitle",
            details={"page_index": page_index, "max_page_index": len(pages) - 1},
        )
    cid = pages[page_index]["cid"]

    aid = view_data.get("aid")
    player_data: dict[str, Any] | None = None
    for player_api in (PLAYER_WBI_API, PLAYER_API):
        try:
            player_data = _ensure_success(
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
            subtitle_info = player_data.get("subtitle") or {}
            subtitle_meta = subtitle_info.get("subtitles") or []
            subtitle_meta = [item for item in subtitle_meta if (item or {}).get("subtitle_url")]
            if subtitle_meta:
                break
        except AdapterError:
            continue

    if player_data is None:
        raise AdapterResponseError(
            message="Failed to fetch player info",
            provider="bili",
            operation="player_info",
            details={"bvid": bvid, "aid": aid, "cid": cid},
        )

    subtitle_info = player_data.get("subtitle") or {}
    subtitle_meta = subtitle_info.get("subtitles") or []
    subtitle_meta = [
        item for item in subtitle_meta if (item or {}).get("subtitle_url")
    ]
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
    ]
    text = "\n".join(segment["content"] for segment in segments if segment["content"])

    return {
        "bvid": bvid,
        "cid": cid,
        "page_index": page_index,
        "language": chosen.get("lan"),
        "language_doc": chosen.get("lan_doc"),
        "segments": segments,
        "text": text,
    }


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
