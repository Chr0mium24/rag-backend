from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "get_xhs_note_info": ("adapters.xhs.article", "get_xhs_note_info"),
    "get_xhs_note_payload": ("adapters.xhs.article", "get_xhs_note_payload"),
    "get_xhs_user_notes": ("adapters.xhs.article", "get_xhs_user_notes"),
    "get_xhs_user_notes_payload": ("adapters.xhs.article", "get_xhs_user_notes_payload"),
    "get_xhs_user_likes": ("adapters.xhs.article", "get_xhs_user_likes"),
    "get_xhs_user_likes_payload": ("adapters.xhs.article", "get_xhs_user_likes_payload"),
    "get_xhs_user_collects": ("adapters.xhs.article", "get_xhs_user_collects"),
    "get_xhs_user_collects_payload": ("adapters.xhs.article", "get_xhs_user_collects_payload"),
    "validate_xhs_cookie": ("adapters.xhs.article", "validate_xhs_cookie"),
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
