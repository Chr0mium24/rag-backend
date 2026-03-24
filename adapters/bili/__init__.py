from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "get_video_payload": ("adapters.bili.video", "get_video_payload"),
    "get_video_subtitle": ("adapters.bili.video", "get_video_subtitle"),
    "get_video_subtitle_text": ("adapters.bili.video", "get_video_subtitle_text"),
    "get_author_videos": ("adapters.bili.favorites", "get_author_videos"),
    "get_author_videos_payload": ("adapters.bili.favorites", "get_author_videos_payload"),
    "get_favorite_folders": ("adapters.bili.favorites", "get_favorite_folders"),
    "get_favorite_folders_payload": ("adapters.bili.favorites", "get_favorite_folders_payload"),
    "get_favorite_folder_content": ("adapters.bili.favorites", "get_favorite_folder_content"),
    "get_favorite_folder_content_payload": ("adapters.bili.favorites", "get_favorite_folder_content_payload"),
    "validate_bili_cookie": ("adapters.bili.auth", "validate_bili_cookie"),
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
