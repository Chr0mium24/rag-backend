from __future__ import annotations

from typing import Any, Literal

from adapters.common import AdapterInputError, AdapterResponseError, request_json

from adapters.bili.auth import _resolve_mid_or_self
from adapters.bili.common import (
    BiliAuthorVideoItem,
    BiliAuthorVideosData,
    BiliAuthorVideosPayload,
    BiliFavoriteContentData,
    BiliFavoriteContentPayload,
    BiliFavoriteFolderItem,
    BiliFavoriteFoldersData,
    BiliFavoriteFoldersPayload,
    FAVORITE_CONTENT_API,
    FAVORITE_FOLDER_API,
    MEDIA_LIST_API,
    SPACE_VIDEO_API,
    _build_video_page_url,
    _ensure_success,
    _format_duration,
    _headers,
    _normalize_cover_url,
    _resolve_mid_input,
)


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
                    "description": item.get("description") if isinstance(item.get("description"), str) else "",
                    "cover_url": _normalize_cover_url(item.get("pic")),
                    "video_url": video_url,
                    "duration": item.get("length") if isinstance(item.get("length"), str) else None,
                    "publish_ts": item.get("created") if isinstance(item.get("created"), int) else None,
                    "play": item.get("play") if isinstance(item.get("play"), int) else None,
                    "danmaku": item.get("video_review") if isinstance(item.get("video_review"), int) else None,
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
                    "danmaku": cnt_info.get("danmaku") if isinstance(cnt_info.get("danmaku"), int) else None,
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
    items: list[dict[str, Any]] = []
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
