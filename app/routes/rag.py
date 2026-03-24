from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from typing import Annotated

from app.api_models import RAGSearchRequest, RAGSourceUpdateRequest
from app.rag_service import RAGServiceError, get_rag_service
from app.rag_text import TextExtractionError, extract_text_from_file, normalize_text_input
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1",
    tags=["api"],
    dependencies=[Depends(require_service_auth)],
)


@router.post("/rag/ingest")
def rag_ingest_api(
    text: Annotated[str | None, Form()] = None,
    title: Annotated[str | None, Form()] = None,
    source_id: Annotated[str | None, Form()] = None,
    metadata_json: Annotated[str | None, Form()] = None,
    file: UploadFile | None = File(default=None),
) -> dict:
    has_text = bool(text and text.strip())
    has_file = file is not None
    if has_text == has_file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Provide exactly one of `text` or `file`."},
        )

    metadata = _parse_metadata_json(metadata_json)
    rag_service = get_rag_service()

    try:
        if has_file and file is not None:
            payload = file.file.read()
            document = extract_text_from_file(
                file_name=file.filename or "upload.bin",
                file_bytes=payload,
                content_type=file.content_type,
                title=title,
            )
        else:
            document = normalize_text_input(text or "", title=title)
        return rag_service.ingest(
            document=document,
            source_id=source_id,
            title=title,
            metadata=metadata,
        )
    except (TextExtractionError, RAGServiceError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(exc)},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"message": "Failed to ingest into RAG.", "error": str(exc)},
        ) from exc


@router.post("/rag/search")
def rag_search_api(req: RAGSearchRequest) -> dict:
    try:
        return get_rag_service().search(
            query=req.query,
            limit=req.limit,
            source_id=req.source_id,
        )
    except RAGServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(exc)},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"message": "Failed to search RAG.", "error": str(exc)},
        ) from exc


@router.get("/rag/sources")
def rag_sources_api(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    try:
        return get_rag_service().list_sources(limit=limit, offset=offset)
    except RAGServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(exc)},
        ) from exc


@router.get("/rag/sources/{source_id}")
def rag_source_detail_api(source_id: str) -> dict:
    try:
        return get_rag_service().get_source(source_id=source_id)
    except RAGServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": str(exc)},
        ) from exc


@router.patch("/rag/sources/{source_id}")
def rag_source_update_api(source_id: str, req: RAGSourceUpdateRequest) -> dict:
    if req.title is None and req.metadata is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Provide at least one of `title` or `metadata`."},
        )
    try:
        return get_rag_service().update_source(
            source_id=source_id,
            title=req.title,
            metadata=req.metadata,
            replace_metadata=req.replace_metadata,
        )
    except RAGServiceError as exc:
        status_code = status.HTTP_404_NOT_FOUND if "not found" in str(exc) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(
            status_code=status_code,
            detail={"message": str(exc)},
        ) from exc


@router.delete("/rag/sources/{source_id}")
def rag_source_delete_api(source_id: str) -> dict:
    try:
        return get_rag_service().delete_source(source_id=source_id)
    except RAGServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": str(exc)},
        ) from exc


def _parse_metadata_json(raw: str | None) -> dict:
    if not raw or not raw.strip():
        return {}
    import json

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "metadata_json must be valid JSON."},
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "metadata_json must decode to an object."},
        )
    return data
