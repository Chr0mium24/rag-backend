from __future__ import annotations

from typing import Literal, TypedDict
from urllib.parse import urlparse

from adapters.common import AdapterInputError, get_adapter_config, get_env, request_text

DEFAULT_JINA_BASE_URL = "https://r.jina.ai"
JINA_API_KEY_ENV = "JINA_API_KEY"


class JinaUrlPayloadData(TypedDict):
    url: str
    text: str


class JinaUrlPayload(TypedDict):
    provider: Literal["jina"]
    input: str
    route: Literal["url"]
    warnings: list[str]
    data: JinaUrlPayloadData


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _get_base_url(base_url: str | None = None) -> str:
    return (base_url or get_adapter_config("jina", "base_url", DEFAULT_JINA_BASE_URL)).rstrip("/")


def _build_headers(api_key: str | None = None) -> dict[str, str]:
    token = (api_key or get_env(JINA_API_KEY_ENV) or "").strip()
    headers = {"Accept": "text/plain"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def parse_url_with_jina(
    url: str,
    api_key: str | None = None,
    base_url: str | None = None,
    timeout: int = 30,
) -> str:
    raw = url.strip()
    if not _is_http_url(raw):
        raise AdapterInputError(
            message="jina input must be a http/https URL",
            provider="jina",
            operation="parse_url_with_jina",
            details={"input": url},
        )

    request_url = f"{_get_base_url(base_url)}/{raw}"
    text = request_text(
        method="GET",
        url=request_url,
        provider="jina",
        operation="parse_url_with_jina",
        headers=_build_headers(api_key=api_key),
        timeout=timeout,
    )
    return text


def get_jina_url_payload(
    url: str,
    api_key: str | None = None,
    base_url: str | None = None,
    timeout: int = 30,
) -> JinaUrlPayload:
    text = parse_url_with_jina(
        url=url,
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
    )
    return {
        "provider": "jina",
        "input": url,
        "route": "url",
        "warnings": [],
        "data": {"url": url, "text": text},
    }
