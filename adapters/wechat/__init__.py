from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "download_wechat_article": ("adapters.wechat.article", "download_wechat_article"),
    "get_wechat_article_content": ("adapters.wechat.article", "get_wechat_article_content"),
    "get_wechat_article_payload": ("adapters.wechat.article", "get_wechat_article_payload"),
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
