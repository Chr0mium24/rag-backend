from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from typing import Annotated

from app.api_models import RAGSearchRequest, RAGSourceUpdateRequest
from app.http_errors import message_http_exception, service_http_exception
from app.json_utils import parse_json_object
from app.rag_app_service import get_rag_application_service
from app.rag_service import RAGServiceError
from app.rag_text import TextExtractionError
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
    try:
        payload = file.file.read() if file is not None else None
        metadata = parse_json_object(metadata_json, field_name="metadata_json")
        return get_rag_application_service().ingest_input(
            text=text,
            file_name=file.filename if file is not None else None,
            file_bytes=payload,
            content_type=file.content_type if file is not None else None,
            title=title,
            source_id=source_id,
            metadata=metadata,
        )
    except ValueError as exc:
        raise message_http_exception(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except (TextExtractionError, RAGServiceError) as exc:
        raise service_http_exception(exc) from exc
    except Exception as exc:  # noqa: BLE001
        raise message_http_exception(
            status.HTTP_502_BAD_GATEWAY,
            "Failed to ingest into RAG.",
            error=str(exc),
        ) from exc


@router.post("/rag/search")
def rag_search_api(req: RAGSearchRequest) -> dict:
    try:
        return get_rag_application_service().search(
            query=req.query,
            limit=req.limit,
            source_id=req.source_id,
        )
    except RAGServiceError as exc:
        raise service_http_exception(exc) from exc
    except Exception as exc:  # noqa: BLE001
        raise message_http_exception(
            status.HTTP_502_BAD_GATEWAY,
            "Failed to search RAG.",
            error=str(exc),
        ) from exc


@router.get("/rag/sources")
def rag_sources_api(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    try:
        return get_rag_application_service().list_sources(limit=limit, offset=offset)
    except RAGServiceError as exc:
        raise service_http_exception(exc) from exc


@router.get("/rag/sources/{source_id}")
def rag_source_detail_api(source_id: str) -> dict:
    try:
        return get_rag_application_service().get_source(source_id=source_id)
    except RAGServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc


@router.patch("/rag/sources/{source_id}")
def rag_source_update_api(source_id: str, req: RAGSourceUpdateRequest) -> dict:
    try:
        return get_rag_application_service().update_source(
            source_id=source_id,
            title=req.title,
            metadata=req.metadata,
            replace_metadata=req.replace_metadata,
        )
    except ValueError as exc:
        raise message_http_exception(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except RAGServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc


@router.delete("/rag/sources/{source_id}")
def rag_source_delete_api(source_id: str) -> dict:
    try:
        return get_rag_application_service().delete_source(source_id=source_id)
    except RAGServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc
