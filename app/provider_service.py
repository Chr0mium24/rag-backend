from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import re
from typing import Any

from adapters.common.errors import AdapterError, AdapterInputError
from adapters.ocr import ocr_text_from_file, ocr_text_from_url
from adapters.xhs import get_xhs_note_payload
from app.input_registry import InputProcessor, build_processors
from app.schemas import (
    AppErrorPayload,
    AppFailurePayload,
    AppResult,
    AppSuccessPayload,
    OCRImageItem,
    ProviderKind,
    ProviderOrUnknown,
)

BVID_PATTERN = re.compile(r"^BV[a-zA-Z0-9]{10}$")


class ProviderService:
    def __init__(self) -> None:
        self._url_processors, self._text_processors = build_processors(
            BVID_PATTERN,
            process_xhs_note=self.handle_xhs_with_image_ocr,
        )

    def process_text(self, text: str) -> AppResult:
        raw = text.strip()

        if not raw:
            exc = AdapterInputError(
                message="Input text is empty.",
                provider="app",
                operation="process_text",
            )
            return _failure(
                provider="unknown",
                input_text=text,
                route="text",
                exc=exc,
            )

        processor = self._select_processor(raw)
        guessed_provider: ProviderOrUnknown = processor.provider if processor else "unknown"
        guessed_route = processor.route if processor else "text"

        try:
            if processor is None:
                raise AdapterInputError(
                    message="Unsupported text input.",
                    provider="app",
                    operation="process_text",
                    details={
                        "hint": (
                            "expect bilibili video/bvid/space url, "
                            "xhs note/user url, wechat url, image url, or generic http/https url"
                        ),
                    },
                )
            return processor.process(raw)
        except Exception as exc:  # noqa: BLE001
            return _failure(
                provider=guessed_provider,
                input_text=raw,
                route=guessed_route,
                exc=exc,
            )

    def process_texts(self, texts: list[str]) -> list[AppResult]:
        return [self.process_text(item) for item in texts]

    def process_file(self, *, file_name: str, file_bytes: bytes) -> AppResult:
        name = (file_name or "").strip() or "upload.bin"
        if not file_bytes:
            exc = AdapterInputError(
                message="Uploaded file is empty.",
                provider="app",
                operation="process_file",
                details={"file_name": name},
            )
            return _failure(
                provider="ocr",
                input_text=name,
                route="file",
                exc=exc,
            )

        try:
            text = ocr_text_from_file(BytesIO(file_bytes))
            return _success(
                provider="ocr",
                input_text=name,
                route="file",
                data={"file_name": name, "text": text},
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(
                provider="ocr",
                input_text=name,
                route="file",
                exc=exc,
            )

    def handle_xhs_with_image_ocr(self, raw: str) -> AppSuccessPayload:
        payload = get_xhs_note_payload(raw)
        data = dict(payload["data"])
        warnings = list(payload.get("warnings", []))
        image_ocr_items: list[OCRImageItem] = []
        text_parts: list[str] = []

        for image_url in data.get("image_urls", []):
            if not isinstance(image_url, str) or not image_url.strip():
                continue
            try:
                ocr_text = ocr_text_from_url(image_url)
                image_ocr_items.append({"url": image_url, "ok": True, "text": ocr_text})
                if ocr_text:
                    text_parts.append(ocr_text)
            except Exception as exc:  # noqa: BLE001
                warnings.append(str(exc))
                image_ocr_items.append(
                    {
                        "url": image_url,
                        "ok": False,
                        "text": "",
                        "error": _adapter_error_payload(exc),
                    }
                )

        data["image_ocr"] = image_ocr_items
        data["image_ocr_total_count"] = len(image_ocr_items)
        data["image_ocr_success_count"] = sum(1 for item in image_ocr_items if item.get("ok"))
        data["image_ocr_text"] = "\n".join(part for part in text_parts if part)
        return _success(
            provider="xhs",
            input_text=raw,
            route=payload.get("route", "url"),
            data=data,
            warnings=warnings,
        )

    def _select_processor(self, raw: str) -> InputProcessor | None:
        for processor in self._url_processors:
            if processor.matches(raw):
                return processor
        for processor in self._text_processors:
            if processor.matches(raw):
                return processor
        return None


@lru_cache(maxsize=1)
def get_provider_service() -> ProviderService:
    return ProviderService()


def _adapter_error_payload(exc: Exception) -> AppErrorPayload:
    if isinstance(exc, AdapterError):
        return {
            "type": type(exc).__name__,
            "provider": exc.provider,
            "operation": exc.operation,
            "message": exc.message,
            "details": exc.details,
        }
    return {
        "type": type(exc).__name__,
        "provider": None,
        "operation": None,
        "message": str(exc),
        "details": {},
    }


def _success(
    *,
    provider: ProviderKind,
    input_text: str,
    route: str,
    data: dict[str, Any],
    warnings: list[str] | None = None,
) -> AppSuccessPayload:
    return {
        "ok": True,
        "provider": provider,
        "input": input_text,
        "route": route,
        "warnings": warnings or [],
        "data": data,
    }


def _failure(
    *,
    provider: ProviderOrUnknown,
    input_text: str,
    route: str,
    exc: Exception,
    warnings: list[str] | None = None,
) -> AppFailurePayload:
    return {
        "ok": False,
        "provider": provider,
        "input": input_text,
        "route": route,
        "warnings": warnings or [],
        "error": _adapter_error_payload(exc),
    }
