from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api_models import MemoryAppendRequest, MemoryReplaceRequest
from app.memory_service import MarkdownMemoryService, MemoryServiceError
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1/memory",
    tags=["memory"],
    dependencies=[Depends(require_service_auth)],
)

memory_service = MarkdownMemoryService()


@router.get("/core")
def get_core_memory_api() -> dict:
    return memory_service.get_core_memory()


@router.put("/core")
def replace_core_memory_api(req: MemoryReplaceRequest) -> dict:
    try:
        return memory_service.replace_core_memory(content=req.content, title=req.title)
    except MemoryServiceError as exc:
        raise _bad_request(str(exc)) from exc


@router.post("/core/append")
def append_core_memory_api(req: MemoryAppendRequest) -> dict:
    try:
        return memory_service.append_core_memory(content=req.content, heading=req.heading)
    except MemoryServiceError as exc:
        raise _bad_request(str(exc)) from exc


@router.get("/sessions")
def list_session_memories_api() -> dict:
    return memory_service.list_session_memories()


@router.get("/sessions/{session_id}")
def get_session_memory_api(session_id: str) -> dict:
    try:
        return memory_service.get_session_memory(session_id=session_id)
    except MemoryServiceError as exc:
        raise _not_found_or_bad_request(str(exc)) from exc


@router.put("/sessions/{session_id}")
def replace_session_memory_api(session_id: str, req: MemoryReplaceRequest) -> dict:
    try:
        return memory_service.replace_session_memory(
            session_id=session_id,
            content=req.content,
            title=req.title,
        )
    except MemoryServiceError as exc:
        raise _not_found_or_bad_request(str(exc)) from exc


@router.post("/sessions/{session_id}/append")
def append_session_memory_api(session_id: str, req: MemoryAppendRequest) -> dict:
    try:
        return memory_service.append_session_memory(
            session_id=session_id,
            content=req.content,
            heading=req.heading,
        )
    except MemoryServiceError as exc:
        raise _not_found_or_bad_request(str(exc)) from exc


@router.delete("/sessions/{session_id}")
def delete_session_memory_api(session_id: str) -> dict:
    try:
        return memory_service.delete_session_memory(session_id=session_id)
    except MemoryServiceError as exc:
        raise _not_found_or_bad_request(str(exc)) from exc


def _bad_request(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"message": message})


def _not_found_or_bad_request(message: str) -> HTTPException:
    status_code = status.HTTP_404_NOT_FOUND if "not found" in message else status.HTTP_400_BAD_REQUEST
    return HTTPException(status_code=status_code, detail={"message": message})
