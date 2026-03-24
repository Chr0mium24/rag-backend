from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routes.cookies import router as cookies_router
from app.routes.debug import router as debug_router
from app.routes.memory import router as memory_router
from app.routes.providers import router as providers_router
from app.routes.rag import router as rag_router
from app.routes.system import router as system_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="RAG Backend API",
        version="0.1.0",
        description="Knowledge ingestion and retrieval backend with provider adapters and RAG APIs.",
    )

    app.include_router(system_router)
    app.include_router(providers_router)
    app.include_router(rag_router)
    app.include_router(memory_router)
    app.include_router(cookies_router)
    app.include_router(debug_router)

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    if frontend_dir.exists():
        app.mount("/ui", StaticFiles(directory=str(frontend_dir), html=True), name="ui")

    return app


app = create_app()
