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
