from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.api_models import ProcessBatchRequest, ProcessTextRequest
from app.router import process_file, process_text, process_texts
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/debug/v1",
    tags=["debug"],
    dependencies=[Depends(require_service_auth)],
)


@router.post("/process_text")
def process_text_api(req: ProcessTextRequest) -> dict:
    return process_text(req.text)


@router.post("/process_batch")
def process_batch_api(req: ProcessBatchRequest) -> dict:
    return {"ok": True, "count": len(req.texts), "items": process_texts(req.texts)}


@router.post("/process_file")
def process_file_api(file: UploadFile = File(...)) -> dict:
    payload = file.file.read()
    return process_file(file_name=file.filename or "upload.bin", file_bytes=payload)
