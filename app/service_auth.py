from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Header, HTTPException, status

from adapters.common import get_env


@lru_cache(maxsize=1)
def _load_service_api_keys() -> set[str]:
    raw = get_env("APP_API_KEYS", "") or ""
    return {item.strip() for item in raw.split(",") if item.strip()}


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    value = authorization.strip()
    if not value or " " not in value:
        return None
    scheme, token = value.split(" ", 1)
    if scheme.lower() != "bearer":
        return None
    token = token.strip()
    return token or None


def require_service_auth(
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> None:
    keys = _load_service_api_keys()
    if not keys:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service auth not configured: APP_API_KEYS is empty.",
        )

    bearer_token = _extract_bearer_token(authorization)
    candidate = x_api_key.strip() if x_api_key else None
    if bearer_token:
        candidate = bearer_token

    if not candidate or candidate not in keys:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
