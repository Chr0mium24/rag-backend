from __future__ import annotations

import importlib
import os
import sys
import threading
import types
from pathlib import Path
from typing import Any, Literal, TypedDict
from urllib.parse import urlparse

from adapters.common import (
    AdapterConfigError,
    AdapterInputError,
    AdapterResponseError,
    ensure_vendor_on_path,
    get_env,
)

XHS_COOKIES_ENV = "XHS_COOKIES"
_XHS_INIT_LOCK = threading.Lock()
_XHS_INITIALIZED = False


class XHSNoteInfo(TypedDict):
    note_id: str | None
    note_url: str
    title: str
    desc: str
    type: str | None
    user_id: str | None
    nickname: str | None
    liked_count: int | None
    collected_count: int | None
    comment_count: int | None
    share_count: int | None
    image_urls: list[str]
    video_url: str | None
    raw: dict[str, Any]


class XHSNotePayload(TypedDict):
    provider: Literal["xhs"]
    input: str
    route: Literal["url"]
    warnings: list[str]
    data: XHSNoteInfo


class XHSUserNoteItem(TypedDict):
    note_id: str | None
    note_url: str | None
    title: str
    desc: str
    type: str | None
    liked_count: int | None
    collected_count: int | None
    comment_count: int | None
    share_count: int | None
    image_urls: list[str]
    video_url: str | None
    publish_ts: int | None


class XHSUserNotesData(TypedDict):
    user_id: str
    user_url: str
    notes: list[XHSUserNoteItem]
    count: int


class XHSUserNotesPayload(TypedDict):
    provider: Literal["xhs"]
    input: str
    route: Literal["author"]
    warnings: list[str]
    data: XHSUserNotesData


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _validate_note_url(note_url: str) -> None:
    if not _is_http_url(note_url):
        raise AdapterInputError(
            message="xhs input must be a URL",
            provider="xhs",
            operation="validate_input",
            details={"input": note_url},
        )
    host = (urlparse(note_url).netloc or "").lower()
    if "xiaohongshu.com" not in host and "xhslink.com" not in host:
        raise AdapterInputError(
            message="xhs URL host is not supported",
            provider="xhs",
            operation="validate_input",
            details={"input": note_url},
        )


def _validate_user_url(user_url: str) -> None:
    if not _is_http_url(user_url):
        raise AdapterInputError(
            message="xhs author input must be a URL",
            provider="xhs",
            operation="validate_user_input",
            details={"input": user_url},
        )
    parsed = urlparse(user_url)
    host = (parsed.netloc or "").lower()
    if "xiaohongshu.com" not in host and "xhslink.com" not in host:
        raise AdapterInputError(
            message="xhs author URL host is not supported",
            provider="xhs",
            operation="validate_user_input",
            details={"input": user_url},
        )
    path = (parsed.path or "").strip("/")
    if "/user/profile/" not in f"/{path}/":
        raise AdapterInputError(
            message="xhs author URL path is not supported",
            provider="xhs",
            operation="validate_user_input",
            details={"input": user_url},
        )


def _pick_image_urls(note_card: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    for image in note_card.get("image_list", []):
        info_list = image.get("info_list") or []
        if not info_list:
            continue
        url = (info_list[-1] or {}).get("url")
        if url:
            urls.append(url)
    return urls


def _pick_video_url(note_card: dict[str, Any]) -> str | None:
    streams = (
        note_card.get("video", {})
        .get("media", {})
        .get("stream", {})
        .get("h264", [])
    )
    for stream in streams:
        if stream.get("master_url"):
            return stream["master_url"]
        if stream.get("url"):
            return stream["url"]
    return None


def _normalize_note_url(value: Any, note_id: str | None) -> str | None:
    if isinstance(value, str) and value.strip():
        url = value.strip()
        if url.startswith("http://") or url.startswith("https://"):
            return url
        if url.startswith("/"):
            return f"https://www.xiaohongshu.com{url}"
    if note_id:
        return f"https://www.xiaohongshu.com/explore/{note_id}"
    return None


def _normalize_user_profile_url(value: str, user_id: str) -> str:
    base = value.split("?", 1)[0]
    if not base.endswith(user_id):
        base = f"https://www.xiaohongshu.com/user/profile/{user_id}"
    return base


def _extract_user_id_from_user_url(user_url: str) -> str:
    parsed = urlparse(user_url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    if len(segments) >= 3 and segments[0] == "user" and segments[1] == "profile":
        return segments[2]
    raise AdapterInputError(
        message="Could not parse xhs user_id from URL",
        provider="xhs",
        operation="parse_user_id",
        details={"input": user_url},
    )


def _build_user_note_item(raw: dict[str, Any]) -> XHSUserNoteItem:
    note_card = raw.get("note_card") if isinstance(raw.get("note_card"), dict) else {}
    interact = note_card.get("interact_info") if isinstance(note_card.get("interact_info"), dict) else {}
    note_id = raw.get("id") if isinstance(raw.get("id"), str) else None
    return {
        "note_id": note_id,
        "note_url": _normalize_note_url(raw.get("url"), note_id),
        "title": note_card.get("title") if isinstance(note_card.get("title"), str) else "",
        "desc": note_card.get("desc") if isinstance(note_card.get("desc"), str) else "",
        "type": note_card.get("type") if isinstance(note_card.get("type"), str) else None,
        "liked_count": interact.get("liked_count")
        if isinstance(interact.get("liked_count"), int)
        else None,
        "collected_count": interact.get("collected_count")
        if isinstance(interact.get("collected_count"), int)
        else None,
        "comment_count": interact.get("comment_count")
        if isinstance(interact.get("comment_count"), int)
        else None,
        "share_count": interact.get("share_count")
        if isinstance(interact.get("share_count"), int)
        else None,
        "image_urls": _pick_image_urls(note_card),
        "video_url": _pick_video_url(note_card),
        "publish_ts": note_card.get("time") if isinstance(note_card.get("time"), int) else None,
    }


def _load_xhs_util_module(vendor_dir: Path) -> None:
    module_name = "xhs_utils.xhs_util"
    if module_name in sys.modules:
        return

    module_path = vendor_dir / "xhs_utils" / "xhs_util.py"
    if not module_path.exists():
        raise AdapterConfigError(
            message="xhs util module file not found",
            provider="xhs",
            operation="load_runtime",
            details={"path": str(module_path)},
        )

    xs_path = (vendor_dir / "static" / "xhs_xs_xsc_56.js").as_posix()
    xray_path = (vendor_dir / "static" / "xhs_xray.js").as_posix()
    crypto_js_path = (vendor_dir / "node_modules" / "crypto-js").as_posix()
    pack1_path = (vendor_dir / "static" / "xhs_xray_pack1.js").as_posix()
    pack2_path = (vendor_dir / "static" / "xhs_xray_pack2.js").as_posix()
    source = module_path.read_text(encoding="utf-8")
    xs_replacement = (
        f"open(r'{xs_path}', 'r', encoding='utf-8').read()"
        f".replace('require(\"crypto-js\")', 'require(\"{crypto_js_path}\")')"
    )
    xray_replacement = (
        f"open(r'{xray_path}', 'r', encoding='utf-8').read()"
        f".replace(\"require('../static/xhs_xray_pack1.js');\", \"require('{pack1_path}');\")"
        f".replace(\"require('./static/xhs_xray_pack1.js');\", \"require('{pack1_path}');\")"
        f".replace(\"require('../static/xhs_xray_pack2.js');\", \"require('{pack2_path}');\")"
        f".replace(\"require('./static/xhs_xray_pack2.js');\", \"require('{pack2_path}');\")"
    )
    source = source.replace(
        "open(r'../static/xhs_xs_xsc_56.js', 'r', encoding='utf-8').read()",
        xs_replacement,
    )
    source = source.replace(
        "open(r'static/xhs_xs_xsc_56.js', 'r', encoding='utf-8').read()",
        xs_replacement,
    )
    source = source.replace(
        "open(r'../static/xhs_xray.js', 'r', encoding='utf-8').read()",
        xray_replacement,
    )
    source = source.replace(
        "open(r'static/xhs_xray.js', 'r', encoding='utf-8').read()",
        xray_replacement,
    )

    module = types.ModuleType(module_name)
    module.__file__ = str(module_path)
    module.__package__ = "xhs_utils"
    sys.modules[module_name] = module
    exec(compile(source, str(module_path), "exec"), module.__dict__)


def _init_xhs_runtime(vendor_dir: Path) -> None:
    global _XHS_INITIALIZED
    if _XHS_INITIALIZED:
        return

    with _XHS_INIT_LOCK:
        if _XHS_INITIALIZED:
            return
        node_modules = vendor_dir / "node_modules"
        if not node_modules.exists():
            raise AdapterConfigError(
                message="xhs node_modules not found, run npm install in vendors/xhs",
                provider="xhs",
                operation="init_runtime",
                details={"node_modules": str(node_modules)},
            )
        existing_node_path = os.getenv("NODE_PATH", "")
        node_path_items = [item for item in existing_node_path.split(os.pathsep) if item]
        node_modules_str = str(node_modules)
        if node_modules_str not in node_path_items:
            node_path_items.insert(0, node_modules_str)
            os.environ["NODE_PATH"] = os.pathsep.join(node_path_items)
        try:
            importlib.import_module("xhs_utils")
            _load_xhs_util_module(vendor_dir)
            importlib.import_module("apis.xhs_pc_apis")
        except Exception as exc:  # noqa: BLE001
            raise AdapterConfigError(
                message="Failed to initialize xhs vendor runtime",
                provider="xhs",
                operation="init_runtime",
                details={"vendor_dir": str(vendor_dir), "error": str(exc)},
            ) from exc
        _XHS_INITIALIZED = True


def get_xhs_note_info(
    note_url: str,
    cookies_str: str | None = None,
    proxies: dict[str, str] | None = None,
) -> XHSNoteInfo:
    _validate_note_url(note_url)
    cookies = cookies_str or get_env(XHS_COOKIES_ENV)
    if not cookies:
        raise AdapterConfigError(
            message=f"Missing cookies. Set env var {XHS_COOKIES_ENV}.",
            provider="xhs",
            operation="get_note_info",
        )

    vendor_dir = ensure_vendor_on_path("xhs")
    _init_xhs_runtime(vendor_dir)
    from apis.xhs_pc_apis import XHS_Apis

    xhs_apis = XHS_Apis()
    success, msg, note_data = xhs_apis.get_note_info(note_url, cookies, proxies)
    if not success:
        raise AdapterResponseError(
            message="XHS API returned failure",
            provider="xhs",
            operation="get_note_info",
            details={"note_url": note_url, "msg": str(msg)},
        )

    items = (note_data or {}).get("data", {}).get("items", [])
    if not items:
        raise AdapterResponseError(
            message="XHS note not found or inaccessible",
            provider="xhs",
            operation="get_note_info",
            details={"note_url": note_url},
        )

    raw = items[0]
    note_card = raw.get("note_card", {})
    user = note_card.get("user", {})
    interact = note_card.get("interact_info", {})

    return {
        "note_id": raw.get("id"),
        "note_url": note_url,
        "title": note_card.get("title", ""),
        "desc": note_card.get("desc", ""),
        "type": note_card.get("type"),
        "user_id": user.get("user_id"),
        "nickname": user.get("nickname"),
        "liked_count": interact.get("liked_count"),
        "collected_count": interact.get("collected_count"),
        "comment_count": interact.get("comment_count"),
        "share_count": interact.get("share_count"),
        "image_urls": _pick_image_urls(note_card),
        "video_url": _pick_video_url(note_card),
        "raw": raw,
    }


def get_xhs_note_payload(
    note_url: str,
    cookies_str: str | None = None,
    proxies: dict[str, str] | None = None,
) -> XHSNotePayload:
    data = get_xhs_note_info(note_url=note_url, cookies_str=cookies_str, proxies=proxies)
    return {
        "provider": "xhs",
        "input": note_url,
        "route": "url",
        "warnings": [],
        "data": data,
    }


def get_xhs_user_notes(
    user_url: str,
    cookies_str: str | None = None,
    proxies: dict[str, str] | None = None,
    limit: int | None = None,
) -> XHSUserNotesData:
    _validate_user_url(user_url)
    cookies = cookies_str or get_env(XHS_COOKIES_ENV)
    if not cookies:
        raise AdapterConfigError(
            message=f"Missing cookies. Set env var {XHS_COOKIES_ENV}.",
            provider="xhs",
            operation="get_user_notes",
        )
    if limit is not None and limit < 1:
        raise AdapterInputError(
            message="limit must be >= 1",
            provider="xhs",
            operation="get_user_notes",
            details={"limit": limit},
        )

    vendor_dir = ensure_vendor_on_path("xhs")
    _init_xhs_runtime(vendor_dir)
    from apis.xhs_pc_apis import XHS_Apis

    xhs_apis = XHS_Apis()
    success, msg, notes = xhs_apis.get_user_all_notes(user_url, cookies, proxies)
    if not success:
        raise AdapterResponseError(
            message="XHS API returned failure",
            provider="xhs",
            operation="get_user_notes",
            details={"user_url": user_url, "msg": str(msg)},
        )

    raw_notes = notes if isinstance(notes, list) else []
    if limit is not None:
        raw_notes = raw_notes[:limit]

    parsed_notes = [_build_user_note_item(item) for item in raw_notes if isinstance(item, dict)]
    user_id = _extract_user_id_from_user_url(user_url)
    return {
        "user_id": user_id,
        "user_url": _normalize_user_profile_url(user_url, user_id),
        "notes": parsed_notes,
        "count": len(parsed_notes),
    }


def get_xhs_user_notes_payload(
    user_url: str,
    cookies_str: str | None = None,
    proxies: dict[str, str] | None = None,
    limit: int | None = None,
) -> XHSUserNotesPayload:
    return {
        "provider": "xhs",
        "input": user_url,
        "route": "author",
        "warnings": [],
        "data": get_xhs_user_notes(
            user_url=user_url,
            cookies_str=cookies_str,
            proxies=proxies,
            limit=limit,
        ),
    }
