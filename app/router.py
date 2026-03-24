from __future__ import annotations

from app.provider_service import get_provider_service
from app.schemas import AppResult, AppSuccessPayload


def handle_xhs_with_image_ocr(raw: str) -> AppSuccessPayload:
    return get_provider_service().handle_xhs_with_image_ocr(raw)


def process_text(text: str) -> AppResult:
    return get_provider_service().process_text(text)


def process_texts(texts: list[str]) -> list[AppResult]:
    return get_provider_service().process_texts(texts)


def process_file(file_name: str, file_bytes: bytes) -> AppResult:
    return get_provider_service().process_file(file_name=file_name, file_bytes=file_bytes)
