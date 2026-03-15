from __future__ import annotations

from io import BytesIO
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.staticfiles import StaticFiles

import adapters
from adapters.common import get_env
from adapters.common import set_env as set_runtime_env
from adapters.common import unset_env as unset_runtime_env
from adapters.common.errors import (
    AdapterConfigError,
    AdapterError,
    AdapterInputError,
    AdapterRequestError,
    AdapterResponseError,
)

from app.api_models import (
    BiliAuthorVideosRequest,
    BiliFavoriteContentRequest,
    BiliFavoriteFoldersRequest,
    BiliVideoRequest,
    HealthResponse,
    JinaUrlRequest,
    OCRUrlRequest,
    ProviderCookieClearRequest,
    ProviderCookieSetRequest,
    ProcessBatchRequest,
    ProcessTextRequest,
    WechatArticleRequest,
    XHSNoteRequest,
    XHSUserRequest,
)
from app.router import process_file, process_text, process_texts

COOKIE_ENV_MAP = {
    "xhs": "XHS_COOKIES",
    "bili": "BILI_COOKIE",
}


@lru_cache(maxsize=1)
def _load_service_api_keys() -> set[str]:
    raw = get_env("APP_API_KEYS", "") or ""
    keys = {item.strip() for item in raw.split(",") if item.strip()}
    return keys


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    value = authorization.strip()
    if not value:
        return None
    if " " not in value:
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


def _adapter_error_detail(exc: Exception) -> dict:
    if isinstance(exc, AdapterError):
        return {
            "type": type(exc).__name__,
            "provider": exc.provider,
            "operation": exc.operation,
            "message": exc.message,
            "details": exc.details,
        }
    return {
        "type": type(exc).__name__,
        "provider": None,
        "operation": None,
        "message": str(exc),
        "details": {},
    }


def _to_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, AdapterInputError):
        code = status.HTTP_400_BAD_REQUEST
    elif isinstance(exc, AdapterConfigError):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(exc, (AdapterRequestError, AdapterResponseError)):
        code = status.HTTP_502_BAD_GATEWAY
    elif isinstance(exc, AdapterError):
        code = status.HTTP_400_BAD_REQUEST
    else:
        code = status.HTTP_500_INTERNAL_SERVER_ERROR
    return HTTPException(status_code=code, detail=_adapter_error_detail(exc))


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


def create_app() -> FastAPI:
    app = FastAPI(
        title="Spider App API",
        version="0.1.0",
        description="Provider-focused API for Bilibili/XHS/Wechat/OCR/Jina. Unified process APIs are debug-only.",
    )

    system_router = APIRouter(tags=["system"])
    api_router = APIRouter(
        prefix="/v1",
        tags=["api"],
        dependencies=[Depends(require_service_auth)],
    )
    debug_router = APIRouter(
        prefix="/debug/v1",
        tags=["debug"],
        dependencies=[Depends(require_service_auth)],
    )

    @system_router.get("/", response_model=HealthResponse)
    def root() -> HealthResponse:
        return HealthResponse()

    @system_router.get("/healthz", response_model=HealthResponse)
    def healthz() -> HealthResponse:
        return HealthResponse()

    @api_router.post("/xhs/note")
    def xhs_note_api(req: XHSNoteRequest) -> dict:
        try:
            return adapters.get_xhs_note_payload(req.note_url)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/xhs/author/notes")
    def xhs_author_notes_api(req: XHSUserRequest) -> dict:
        try:
            return adapters.get_xhs_user_notes_payload(req.user_url, limit=req.limit)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/xhs/user/likes")
    def xhs_user_likes_api(req: XHSUserRequest) -> dict:
        try:
            return adapters.get_xhs_user_likes_payload(req.user_url, limit=req.limit)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/xhs/user/collects")
    def xhs_user_collects_api(req: XHSUserRequest) -> dict:
        try:
            return adapters.get_xhs_user_collects_payload(req.user_url, limit=req.limit)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/bili/video")
    def bili_video_api(req: BiliVideoRequest) -> dict:
        try:
            return adapters.get_video_payload(
                req.video_url_or_bvid,
                page_index=req.page_index,
                prefer_lang=req.prefer_lang,
            )
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/bili/author/videos")
    def bili_author_videos_api(req: BiliAuthorVideosRequest) -> dict:
        try:
            return adapters.get_author_videos_payload(
                mid_or_url=req.mid_or_url,
                page=req.page,
                page_size=req.page_size,
                keyword=req.keyword,
                order=req.order,
            )
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/bili/favorites/folders")
    def bili_favorite_folders_api(req: BiliFavoriteFoldersRequest) -> dict:
        try:
            return adapters.get_favorite_folders_payload(req.mid_or_url)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/bili/favorites/content")
    def bili_favorite_content_api(req: BiliFavoriteContentRequest) -> dict:
        try:
            return adapters.get_favorite_folder_content_payload(
                media_id=req.media_id,
                page=req.page,
                page_size=req.page_size,
                keyword=req.keyword,
                order=req.order,
                tid=req.tid,
            )
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/wechat/article")
    def wechat_article_api(req: WechatArticleRequest) -> dict:
        try:
            return adapters.get_wechat_article_payload(req.url, fmt=req.fmt)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/jina/url")
    def jina_url_api(req: JinaUrlRequest) -> dict:
        try:
            return adapters.get_jina_url_payload(req.url)
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/ocr/url")
    def ocr_url_api(req: OCRUrlRequest) -> dict:
        try:
            text = adapters.ocr_text_from_url(req.url)
            return {
                "provider": "ocr",
                "input": req.url,
                "route": "url",
                "warnings": [],
                "data": {"text": text},
            }
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.post("/ocr/file")
    def ocr_file_api(file: UploadFile = File(...)) -> dict:
        payload = file.file.read()
        if not payload:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "Uploaded file is empty.", "file_name": file.filename or "upload.bin"},
            )
        name = file.filename or "upload.bin"
        try:
            text = adapters.ocr_text_from_file(BytesIO(payload))
            return {
                "provider": "ocr",
                "input": name,
                "route": "file",
                "warnings": [],
                "data": {"file_name": name, "text": text},
            }
        except Exception as exc:  # noqa: BLE001
            raise _to_http_exception(exc) from exc

    @api_router.get("/config/cookies")
    def cookies_status_api() -> dict:
        return {"ok": True, "items": [_cookie_status(provider) for provider in COOKIE_ENV_MAP]}

    @api_router.post("/config/cookies")
    def set_cookie_api(req: ProviderCookieSetRequest) -> dict:
        cookie = req.cookie.strip()
        if not cookie:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"message": "cookie is empty"})
        env_name = COOKIE_ENV_MAP[req.provider]
        set_runtime_env(env_name, cookie)
        return {"ok": True, "item": _cookie_status(req.provider)}

    @api_router.post("/config/cookies/clear")
    def clear_cookie_api(req: ProviderCookieClearRequest) -> dict:
        env_name = COOKIE_ENV_MAP[req.provider]
        unset_runtime_env(env_name)
        return {"ok": True, "item": _cookie_status(req.provider)}

    @debug_router.post("/process_text")
    def process_text_api(req: ProcessTextRequest) -> dict:
        return process_text(req.text)

    @debug_router.post("/process_batch")
    def process_batch_api(req: ProcessBatchRequest) -> dict:
        return {"ok": True, "count": len(req.texts), "items": process_texts(req.texts)}

    @debug_router.post("/process_file")
    def process_file_api(file: UploadFile = File(...)) -> dict:
        payload = file.file.read()
        return process_file(file_name=file.filename or "upload.bin", file_bytes=payload)

    app.include_router(system_router)
    app.include_router(api_router)
    app.include_router(debug_router)

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.exists():
        app.mount("/ui", StaticFiles(directory=str(frontend_dir), html=True), name="ui")

    return app


app = create_app()
