from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_MAP = {
    "ocr_text_from_file": ("adapters.ocr.baidu", "ocr_text_from_file"),
    "ocr_text_from_path": ("adapters.ocr.baidu", "ocr_text_from_path"),
    "ocr_text_from_url": ("adapters.ocr.baidu", "ocr_text_from_url"),
    "ocr_text_from_base64": ("adapters.ocr.baidu", "ocr_text_from_base64"),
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
