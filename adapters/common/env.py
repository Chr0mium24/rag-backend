from __future__ import annotations

import os
from pathlib import Path

_ENV_LOADED = False


def load_env_file(env_path: str = ".env") -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return

    path = Path(env_path)
    if not path.exists():
        _ENV_LOADED = True
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value

    _ENV_LOADED = True


def get_env(name: str, default: str | None = None) -> str | None:
    load_env_file()
    return os.getenv(name, default)


def set_env(name: str, value: str) -> None:
    load_env_file()
    os.environ[name] = value


def unset_env(name: str) -> None:
    load_env_file()
    os.environ.pop(name, None)


def require_env(name: str) -> str:
    value = get_env(name)
    if not value:
        raise RuntimeError(f"Missing required env var: {name}")
    return value
