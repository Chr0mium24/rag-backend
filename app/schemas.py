from __future__ import annotations

from typing import Any, Literal, TypeAlias, TypedDict


ProviderKind: TypeAlias = Literal["bili", "xhs", "wechat", "ocr", "jina"]
ProviderOrUnknown: TypeAlias = ProviderKind | Literal["unknown"]


class AppErrorPayload(TypedDict):
    type: str
    provider: str | None
    operation: str | None
    message: str
    details: dict[str, Any]


class OCRImageItem(TypedDict, total=False):
    url: str
    ok: bool
    text: str
    error: AppErrorPayload


class AppSuccessPayload(TypedDict):
    ok: Literal[True]
    provider: ProviderKind
    input: str
    route: str
    warnings: list[str]
    data: dict[str, Any]


class AppFailurePayload(TypedDict):
    ok: Literal[False]
    provider: ProviderOrUnknown
    input: str
    route: str
    warnings: list[str]
    error: AppErrorPayload


AppResult: TypeAlias = AppSuccessPayload | AppFailurePayload
