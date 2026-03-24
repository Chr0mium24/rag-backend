from __future__ import annotations

from adapters.common import AdapterConfigError, AdapterError, AdapterResponseError, get_env, request_json

from adapters.bili.common import (
    BiliCookieValidationResult,
    NAV_API,
    _ensure_success,
    _headers,
    _resolve_mid_input,
)


def _resolve_mid_or_self(mid_or_url: str | None) -> tuple[int, str]:
    raw = (mid_or_url or "").strip()
    if raw:
        return _resolve_mid_input(raw)

    cookie = get_env("BILI_COOKIE", "").strip()
    if not cookie:
        raise AdapterConfigError(
            message="Missing BILI_COOKIE. Set env var BILI_COOKIE or pass mid_or_url.",
            provider="bili",
            operation="resolve_author_input",
        )

    nav_data = _ensure_success(
        request_json(
            method="GET",
            url=NAV_API,
            provider="bili",
            operation="nav",
            headers=_headers(),
            timeout=15,
        ),
        operation="nav",
    )
    mid = nav_data.get("mid")
    if not isinstance(mid, int):
        raise AdapterResponseError(
            message="Missing mid in nav response",
            provider="bili",
            operation="nav",
            details={"response": nav_data},
        )
    return mid, f"https://space.bilibili.com/{mid}"


def validate_bili_cookie(cookie_str: str | None = None) -> BiliCookieValidationResult:
    cookie = (cookie_str or get_env("BILI_COOKIE", "") or "").strip()
    if not cookie:
        return {
            "provider": "bili",
            "configured": False,
            "valid": False,
            "status": "missing",
            "detail": "Missing BILI_COOKIE.",
            "account": {},
            "code": None,
            "is_login": None,
        }

    try:
        payload = request_json(
            method="GET",
            url=NAV_API,
            provider="bili",
            operation="validate_cookie",
            headers=_headers(cookie),
            timeout=15,
        )
    except AdapterError as exc:
        return {
            "provider": "bili",
            "configured": True,
            "valid": False,
            "status": "error",
            "detail": str(exc),
            "account": {},
            "code": None,
            "is_login": None,
        }

    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    is_login = bool(data.get("isLogin"))
    valid = payload.get("code") == 0 and is_login
    account: dict[str, object] = {}
    if isinstance(data.get("mid"), int):
        account["mid"] = data["mid"]
        account["homepage"] = f"https://space.bilibili.com/{data['mid']}"
    if isinstance(data.get("uname"), str) and data.get("uname"):
        account["uname"] = data["uname"]
    if isinstance(data.get("level_info"), dict):
        current_level = data["level_info"].get("current_level")
        if isinstance(current_level, int):
            account["level"] = current_level

    return {
        "provider": "bili",
        "configured": True,
        "valid": valid,
        "status": "valid" if valid else "invalid",
        "detail": str(payload.get("message") or ("ok" if valid else "cookie invalid")),
        "account": account,
        "code": payload.get("code") if isinstance(payload.get("code"), int) else None,
        "is_login": is_login,
    }
