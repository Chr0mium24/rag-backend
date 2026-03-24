from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "parse_url_with_jina": ("adapters.jina", "parse_url_with_jina"),
    "get_jina_url_payload": ("adapters.jina", "get_jina_url_payload"),
    "get_video_payload": ("adapters.bili", "get_video_payload"),
    "get_video_subtitle": ("adapters.bili", "get_video_subtitle"),
    "get_video_subtitle_text": ("adapters.bili", "get_video_subtitle_text"),
    "get_author_videos": ("adapters.bili", "get_author_videos"),
    "get_author_videos_payload": ("adapters.bili", "get_author_videos_payload"),
    "get_favorite_folders": ("adapters.bili", "get_favorite_folders"),
    "get_favorite_folders_payload": ("adapters.bili", "get_favorite_folders_payload"),
    "get_favorite_folder_content": ("adapters.bili", "get_favorite_folder_content"),
    "get_favorite_folder_content_payload": ("adapters.bili", "get_favorite_folder_content_payload"),
    "validate_bili_cookie": ("adapters.bili", "validate_bili_cookie"),
    "get_xhs_note_info": ("adapters.xhs", "get_xhs_note_info"),
    "get_xhs_note_payload": ("adapters.xhs", "get_xhs_note_payload"),
    "get_xhs_user_notes": ("adapters.xhs", "get_xhs_user_notes"),
    "get_xhs_user_notes_payload": ("adapters.xhs", "get_xhs_user_notes_payload"),
    "get_xhs_user_likes": ("adapters.xhs", "get_xhs_user_likes"),
    "get_xhs_user_likes_payload": ("adapters.xhs", "get_xhs_user_likes_payload"),
    "get_xhs_user_collects": ("adapters.xhs", "get_xhs_user_collects"),
    "get_xhs_user_collects_payload": ("adapters.xhs", "get_xhs_user_collects_payload"),
    "validate_xhs_cookie": ("adapters.xhs", "validate_xhs_cookie"),
    "get_wechat_article_content": ("adapters.wechat", "get_wechat_article_content"),
    "download_wechat_article": ("adapters.wechat", "download_wechat_article"),
    "get_wechat_article_payload": ("adapters.wechat", "get_wechat_article_payload"),
    "ocr_text_from_file": ("adapters.ocr", "ocr_text_from_file"),
    "ocr_text_from_path": ("adapters.ocr", "ocr_text_from_path"),
    "ocr_text_from_url": ("adapters.ocr", "ocr_text_from_url"),
    "ocr_text_from_base64": ("adapters.ocr", "ocr_text_from_base64"),
}

__all__ = list(_EXPORT_MAP.keys())


def __getattr__(name: str) -> Any:
    if name not in _EXPORT_MAP:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module_name, attr_name = _EXPORT_MAP[name]
    module = import_module(module_name)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(__all__))
