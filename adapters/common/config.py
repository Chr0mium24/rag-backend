from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_CONFIG_CACHE: dict[str, Any] | None = None
_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "adapters.json"


def load_adapter_config(config_path: str | Path | None = None) -> dict[str, Any]:
    global _CONFIG_CACHE
    if _CONFIG_CACHE is not None:
        return _CONFIG_CACHE

    path = Path(config_path) if config_path else _CONFIG_PATH
    if not path.exists():
        _CONFIG_CACHE = {}
        return _CONFIG_CACHE

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        _CONFIG_CACHE = {}
        return _CONFIG_CACHE

    if not isinstance(data, dict):
        _CONFIG_CACHE = {}
        return _CONFIG_CACHE

    _CONFIG_CACHE = data
    return _CONFIG_CACHE


def get_adapter_config(provider: str, key: str, default: Any = None) -> Any:
    data = load_adapter_config()
    provider_obj = data.get(provider)
    if not isinstance(provider_obj, dict):
        return default
    return provider_obj.get(key, default)


def get_provider_config(provider: str) -> dict[str, Any]:
    data = load_adapter_config()
    provider_obj = data.get(provider)
    if isinstance(provider_obj, dict):
        return provider_obj
    return {}
