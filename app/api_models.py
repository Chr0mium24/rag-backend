from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    ok: bool = True
    service: str = "rag-backend"


class ProcessTextRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Single input text to route and process.")


class ProcessBatchRequest(BaseModel):
    texts: list[str] = Field(
        ...,
        min_length=1,
        description="Batch input texts to route and process.",
    )


class XHSNoteRequest(BaseModel):
    note_url: str = Field(..., min_length=1, description="XHS note URL.")


class XHSUserRequest(BaseModel):
    user_url: str = Field(..., min_length=1, description="XHS user profile URL.")
    limit: int | None = Field(
        default=None,
        ge=1,
        description="Optional max notes to return.",
    )


class BiliVideoRequest(BaseModel):
    video_url_or_bvid: str = Field(..., min_length=1, description="Bilibili video URL or BVID.")
    page_index: int = Field(default=0, ge=0, description="Video page index.")
    prefer_lang: str | None = Field(default=None, description="Preferred subtitle language.")


class BiliAuthorVideosRequest(BaseModel):
    mid_or_url: str = Field(..., min_length=1, description="Bilibili author URL or mid.")
    page: int = Field(default=1, ge=1, description="Page number.")
    page_size: int = Field(default=20, ge=1, le=50, description="Page size.")
    keyword: str = Field(default="", description="Optional keyword filter.")
    order: Literal["pubdate", "click", "stow"] = Field(default="pubdate", description="Sort order.")


class BiliFavoriteFoldersRequest(BaseModel):
    mid_or_url: str | None = Field(
        default=None,
        description="Bilibili author URL or mid. Leave empty to use self from BILI_COOKIE.",
    )


class BiliFavoriteContentRequest(BaseModel):
    media_id: int = Field(..., ge=1, description="Favorite folder media_id.")
    page: int = Field(default=1, ge=1, description="Page number.")
    page_size: int = Field(default=20, ge=1, le=50, description="Page size.")
    keyword: str = Field(default="", description="Optional keyword filter.")
    order: Literal["mtime", "view", "pubtime"] = Field(default="mtime", description="Sort order.")
    tid: int = Field(default=0, ge=0, description="Partition id, 0 for all.")


class WechatArticleRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Wechat article URL.")
    fmt: Literal["auto", "html", "json"] = Field(default="json", description="Output format.")


class JinaUrlRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Generic URL for Jina parsing.")


class OCRUrlRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Image URL for OCR.")


class RAGSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query.")
    limit: int = Field(default=5, ge=1, le=20, description="Max chunks to return.")
    source_id: str | None = Field(default=None, description="Optional source filter.")


class RAGSourceUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, description="Optional new source title.")
    metadata: dict | None = Field(default=None, description="Optional metadata patch or replacement.")
    replace_metadata: bool = Field(
        default=False,
        description="If true, replace metadata instead of merging it.",
    )


class MemoryReplaceRequest(BaseModel):
    content: str = Field(default="", description="Full markdown content to store.")
    title: str | None = Field(default=None, min_length=1, description="Optional display title.")


class MemoryAppendRequest(BaseModel):
    content: str = Field(..., min_length=1, description="Markdown content to append.")
    heading: str | None = Field(default=None, min_length=1, description="Optional markdown section heading.")


class ProviderCookieSetRequest(BaseModel):
    provider: Literal["xhs", "bili"] = Field(..., description="Provider key.")
    cookie: str = Field(..., min_length=1, description="Raw cookie string.")


class ProviderCookieLoginRequest(BaseModel):
    provider: Literal["xhs", "bili"] = Field(..., description="Provider key.")
    cookie: str = Field(..., min_length=1, description="Raw cookie string to validate and store.")


class ProviderCookieClearRequest(BaseModel):
    provider: Literal["xhs", "bili"] = Field(..., description="Provider key.")
