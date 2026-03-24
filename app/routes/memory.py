from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.api_models import MemoryAppendRequest, MemoryReplaceRequest
from app.http_errors import service_http_exception
from app.memory_app_service import get_memory_application_service
from app.memory_service import MemoryServiceError
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1/memory",
    tags=["memory"],
    dependencies=[Depends(require_service_auth)],
)


@router.get("/core")
def get_core_memory_api() -> dict:
    return get_memory_application_service().get_core()


@router.put("/core")
def replace_core_memory_api(req: MemoryReplaceRequest) -> dict:
    try:
        return get_memory_application_service().replace_core(content=req.content, title=req.title)
    except MemoryServiceError as exc:
        raise service_http_exception(exc) from exc


@router.post("/core/append")
def append_core_memory_api(req: MemoryAppendRequest) -> dict:
    try:
        return get_memory_application_service().append_core(content=req.content, heading=req.heading)
    except MemoryServiceError as exc:
        raise service_http_exception(exc) from exc


@router.get("/sessions")
def list_session_memories_api() -> dict:
    return get_memory_application_service().list_sessions()


@router.get("/sessions/{session_id}")
def get_session_memory_api(session_id: str) -> dict:
    try:
        return get_memory_application_service().get_session(session_id=session_id)
    except MemoryServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc


@router.put("/sessions/{session_id}")
def replace_session_memory_api(session_id: str, req: MemoryReplaceRequest) -> dict:
    try:
        return get_memory_application_service().replace_session(
            session_id=session_id,
            content=req.content,
            title=req.title,
        )
    except MemoryServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc


@router.post("/sessions/{session_id}/append")
def append_session_memory_api(session_id: str, req: MemoryAppendRequest) -> dict:
    try:
        return get_memory_application_service().append_session(
            session_id=session_id,
            content=req.content,
            heading=req.heading,
        )
    except MemoryServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc


@router.delete("/sessions/{session_id}")
def delete_session_memory_api(session_id: str) -> dict:
    try:
        return get_memory_application_service().delete_session(session_id=session_id)
    except MemoryServiceError as exc:
        raise service_http_exception(exc, not_found_status=status.HTTP_404_NOT_FOUND) from exc
