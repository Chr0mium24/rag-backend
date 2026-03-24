from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from adapters.bili import validate_bili_cookie
from adapters.common import get_env
from adapters.common import set_env as set_runtime_env
from adapters.common import unset_env as unset_runtime_env
from adapters.xhs import validate_xhs_cookie
from app.api_models import ProviderCookieClearRequest, ProviderCookieLoginRequest, ProviderCookieSetRequest
from app.service_auth import require_service_auth

COOKIE_ENV_MAP = {
    "xhs": "XHS_COOKIES",
    "bili": "BILI_COOKIE",
}

router = APIRouter(
    prefix="/v1",
    tags=["api"],
    dependencies=[Depends(require_service_auth)],
)


@router.get("/config/cookies")
def cookies_status_api() -> dict:
    return {"ok": True, "items": [_cookie_status(provider) for provider in COOKIE_ENV_MAP]}


@router.get("/config/cookies/validate")
def cookies_validate_api(
    provider: Annotated[str | None, Query(description="Optional provider filter: bili or xhs")] = None,
) -> dict:
    if provider is None:
        providers = list(COOKIE_ENV_MAP)
    else:
        candidate = provider.strip().lower()
        if candidate not in COOKIE_ENV_MAP:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "provider must be one of: bili, xhs"},
            )
        providers = [candidate]
    return {"ok": True, "items": [_validate_cookie(item) for item in providers]}


@router.post("/config/cookies/login")
def cookie_login_api(req: ProviderCookieLoginRequest) -> dict:
    cookie = req.cookie.strip()
    if not cookie:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"message": "cookie is empty"})

    validation = _validate_cookie_candidate(req.provider, cookie)
    if not validation.get("valid"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": "Cookie login failed.", "item": validation},
        )

    env_name = COOKIE_ENV_MAP[req.provider]
    set_runtime_env(env_name, cookie)
    return {"ok": True, "item": _validate_cookie(req.provider)}


@router.post("/config/cookies")
def set_cookie_api(req: ProviderCookieSetRequest) -> dict:
    cookie = req.cookie.strip()
    if not cookie:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"message": "cookie is empty"})
    env_name = COOKIE_ENV_MAP[req.provider]
    set_runtime_env(env_name, cookie)
    return {"ok": True, "item": _cookie_status(req.provider)}


@router.post("/config/cookies/clear")
def clear_cookie_api(req: ProviderCookieClearRequest) -> dict:
    env_name = COOKIE_ENV_MAP[req.provider]
    unset_runtime_env(env_name)
    return {"ok": True, "item": _cookie_status(req.provider)}


def _mask_value(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 12:
        return "*" * len(value)
    return f"{value[:6]}...{value[-4:]}"


def _cookie_status(provider: str) -> dict:
    env_name = COOKIE_ENV_MAP[provider]
    value = (get_env(env_name, "") or "").strip()
    return {
        "provider": provider,
        "env": env_name,
        "configured": bool(value),
        "length": len(value),
        "preview": _mask_value(value),
    }


def _validate_cookie(provider: str) -> dict:
    status_payload = _cookie_status(provider)
    if provider == "bili":
        validation = validate_bili_cookie()
    elif provider == "xhs":
        validation = validate_xhs_cookie()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": f"Unsupported provider: {provider}"},
        )
    return {**status_payload, **validation}


def _validate_cookie_candidate(provider: str, cookie: str) -> dict:
    if provider == "bili":
        return validate_bili_cookie(cookie)
    if provider == "xhs":
        return validate_xhs_cookie(cookie)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"message": f"Unsupported provider: {provider}"},
    )
