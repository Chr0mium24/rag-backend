from __future__ import annotations

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    ok: bool = True
    service: str = "spider-app"


class ProcessTextRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Single input text to route and process.")


class ProcessBatchRequest(BaseModel):
    texts: list[str] = Field(
        ...,
        min_length=1,
        description="Batch input texts to route and process.",
    )
