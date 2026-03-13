from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.staticfiles import StaticFiles

from adapters.common import get_env

from app.api_models import HealthResponse, ProcessBatchRequest, ProcessTextRequest
from app.router import process_file, process_text, process_texts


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


def create_app() -> FastAPI:
    app = FastAPI(
        title="Spider App API",
        version="0.1.0",
        description="Unified text routing for bilibili/xhs/wechat/ocr adapters.",
    )

    system_router = APIRouter(tags=["system"])
    process_router = APIRouter(
        prefix="/v1",
        tags=["process"],
        dependencies=[Depends(require_service_auth)],
    )

    @system_router.get("/", response_model=HealthResponse)
    def root() -> HealthResponse:
        return HealthResponse()

    @system_router.get("/healthz", response_model=HealthResponse)
    def healthz() -> HealthResponse:
        return HealthResponse()

    @process_router.post("/process_text")
    def process_text_api(req: ProcessTextRequest) -> dict:
        return process_text(req.text)

    @process_router.post("/process_batch")
    def process_batch_api(req: ProcessBatchRequest) -> dict:
        return {"ok": True, "count": len(req.texts), "items": process_texts(req.texts)}

    @process_router.post("/process_file")
    def process_file_api(file: UploadFile = File(...)) -> dict:
        payload = file.file.read()
        return process_file(file_name=file.filename or "upload.bin", file_bytes=payload)

    app.include_router(system_router)
    app.include_router(process_router)

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.exists():
        app.mount("/ui", StaticFiles(directory=str(frontend_dir), html=True), name="ui")

    return app


app = create_app()
