from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "get_video_payload": ("adapters.bili.subtitle", "get_video_payload"),
    "get_video_subtitle": ("adapters.bili.subtitle", "get_video_subtitle"),
    "get_video_subtitle_text": ("adapters.bili.subtitle", "get_video_subtitle_text"),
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
