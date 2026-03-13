from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from adapters.common import ensure_vendor_on_path, get_env

XHS_COOKIES_ENV = "XHS_COOKIES"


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


@contextmanager
def _pushd(path: Path):
    old_cwd = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old_cwd)


def get_xhs_note_info(
    note_url: str,
    cookies_str: str | None = None,
    proxies: dict[str, str] | None = None,
) -> dict[str, Any]:
    cookies = cookies_str or get_env(XHS_COOKIES_ENV)
    if not cookies:
        raise RuntimeError(f"Missing cookies. Set env var {XHS_COOKIES_ENV}.")

    vendor_dir = ensure_vendor_on_path("xhs")
    with _pushd(vendor_dir):
        from apis.xhs_pc_apis import XHS_Apis

        xhs_apis = XHS_Apis()
        success, msg, note_data = xhs_apis.get_note_info(note_url, cookies, proxies)
    if not success:
        raise RuntimeError(f"XHS API error: {msg}")

    items = (note_data or {}).get("data", {}).get("items", [])
    if not items:
        raise RuntimeError(f"XHS note not found or inaccessible: {note_url}")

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
