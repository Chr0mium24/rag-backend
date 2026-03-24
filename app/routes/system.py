from __future__ import annotations

from fastapi import APIRouter

from app.api_models import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/", response_model=HealthResponse)
def root() -> HealthResponse:
    return HealthResponse()


@router.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse()
