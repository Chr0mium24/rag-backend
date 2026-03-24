from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api_models import ProviderCookieClearRequest, ProviderCookieLoginRequest, ProviderCookieSetRequest
from app.cookie_service import CookieLoginError, CookieServiceError, get_cookie_service
from app.http_errors import service_http_exception
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1",
    tags=["api"],
    dependencies=[Depends(require_service_auth)],
)


@router.get("/config/cookies")
def cookies_status_api() -> dict:
    return get_cookie_service().list_status()


@router.get("/config/cookies/validate")
def cookies_validate_api(
    provider: Annotated[str | None, Query(description="Optional provider filter: bili or xhs")] = None,
) -> dict:
    try:
        return get_cookie_service().validate(provider=provider)
    except CookieServiceError as exc:
        raise service_http_exception(exc) from exc


@router.post("/config/cookies/login")
def cookie_login_api(req: ProviderCookieLoginRequest) -> dict:
    try:
        return get_cookie_service().login(provider=req.provider, cookie=req.cookie)
    except CookieLoginError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": str(exc), "item": exc.validation},
        ) from exc
    except CookieServiceError as exc:
        raise service_http_exception(exc) from exc


@router.post("/config/cookies")
def set_cookie_api(req: ProviderCookieSetRequest) -> dict:
    try:
        return get_cookie_service().set_cookie(provider=req.provider, cookie=req.cookie)
    except CookieServiceError as exc:
        raise service_http_exception(exc) from exc


@router.post("/config/cookies/clear")
def clear_cookie_api(req: ProviderCookieClearRequest) -> dict:
    try:
        return get_cookie_service().clear_cookie(provider=req.provider)
    except CookieServiceError as exc:
        raise service_http_exception(exc) from exc
