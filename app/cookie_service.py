from __future__ import annotations

from functools import lru_cache
from typing import Callable

from adapters.bili import validate_bili_cookie
from adapters.common import get_env
from adapters.common import set_env as set_runtime_env
from adapters.common import unset_env as unset_runtime_env
from adapters.xhs import validate_xhs_cookie

COOKIE_ENV_MAP = {
    "xhs": "XHS_COOKIES",
    "bili": "BILI_COOKIE",
}
COOKIE_VALIDATORS: dict[str, Callable[[str | None], dict]] = {
    "bili": validate_bili_cookie,
    "xhs": validate_xhs_cookie,
}


class CookieServiceError(RuntimeError):
    pass


class CookieLoginError(CookieServiceError):
    def __init__(self, message: str, *, validation: dict | None = None) -> None:
        super().__init__(message)
        self.validation = validation or {}


class CookieService:
    def list_status(self) -> dict:
        return {"ok": True, "items": [self.cookie_status(provider) for provider in COOKIE_ENV_MAP]}

    def validate(self, *, provider: str | None = None) -> dict:
        providers = [self._normalize_provider(provider)] if provider is not None else list(COOKIE_ENV_MAP)
        return {"ok": True, "items": [self._validate_cookie(item) for item in providers]}

    def login(self, *, provider: str, cookie: str) -> dict:
        normalized_provider = self._normalize_provider(provider)
        normalized_cookie = self._require_cookie(cookie)
        validation = self._validate_cookie_candidate(normalized_provider, normalized_cookie)
        if not validation.get("valid"):
            raise CookieLoginError("Cookie login failed.", validation=validation)

        set_runtime_env(COOKIE_ENV_MAP[normalized_provider], normalized_cookie)
        return {"ok": True, "item": self._validate_cookie(normalized_provider)}

    def set_cookie(self, *, provider: str, cookie: str) -> dict:
        normalized_provider = self._normalize_provider(provider)
        normalized_cookie = self._require_cookie(cookie)
        set_runtime_env(COOKIE_ENV_MAP[normalized_provider], normalized_cookie)
        return {"ok": True, "item": self.cookie_status(normalized_provider)}

    def clear_cookie(self, *, provider: str) -> dict:
        normalized_provider = self._normalize_provider(provider)
        unset_runtime_env(COOKIE_ENV_MAP[normalized_provider])
        return {"ok": True, "item": self.cookie_status(normalized_provider)}

    def cookie_status(self, provider: str) -> dict:
        normalized_provider = self._normalize_provider(provider)
        env_name = COOKIE_ENV_MAP[normalized_provider]
        value = (get_env(env_name, "") or "").strip()
        return {
            "provider": normalized_provider,
            "env": env_name,
            "configured": bool(value),
            "length": len(value),
            "preview": _mask_value(value),
        }

    def _validate_cookie(self, provider: str) -> dict:
        return {**self.cookie_status(provider), **self._validate_cookie_candidate(provider, None)}

    def _validate_cookie_candidate(self, provider: str, cookie: str | None) -> dict:
        return COOKIE_VALIDATORS[self._normalize_provider(provider)](cookie)

    def _normalize_provider(self, provider: str | None) -> str:
        candidate = str(provider or "").strip().lower()
        if candidate not in COOKIE_ENV_MAP:
            raise CookieServiceError("provider must be one of: bili, xhs")
        return candidate

    def _require_cookie(self, cookie: str) -> str:
        normalized_cookie = cookie.strip()
        if not normalized_cookie:
            raise CookieServiceError("cookie is empty")
        return normalized_cookie


@lru_cache(maxsize=1)
def get_cookie_service() -> CookieService:
    return CookieService()


def _mask_value(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 12:
        return "*" * len(value)
    return f"{value[:6]}...{value[-4:]}"
