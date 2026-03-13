from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.api_models import HealthResponse, ProcessBatchRequest, ProcessTextRequest
from app.router import process_text, process_texts


def create_app() -> FastAPI:
    app = FastAPI(
        title="Spider App API",
        version="0.1.0",
        description="Unified text routing for bilibili/xhs/wechat/ocr adapters.",
    )

    router = APIRouter()

    @router.get("/", response_model=HealthResponse, tags=["system"])
    def root() -> HealthResponse:
        return HealthResponse()

    @router.get("/healthz", response_model=HealthResponse, tags=["system"])
    def healthz() -> HealthResponse:
        return HealthResponse()

    @router.post("/v1/process_text", tags=["process"])
    def process_text_api(req: ProcessTextRequest) -> dict:
        return process_text(req.text)

    @router.post("/v1/process_batch", tags=["process"])
    def process_batch_api(req: ProcessBatchRequest) -> dict:
        return {"ok": True, "count": len(req.texts), "items": process_texts(req.texts)}

    app.include_router(router)
    return app


app = create_app()
