from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from app.rag_service import RAGService, get_rag_service
from app.rag_text import extract_text_from_file, normalize_text_input


class RAGApplicationService:
    def __init__(self, rag_service: RAGService | None = None) -> None:
        self._rag_service = rag_service or get_rag_service()

    def ingest_input(
        self,
        *,
        text: str | None = None,
        file_name: str | None = None,
        file_bytes: bytes | None = None,
        content_type: str | None = None,
        title: str | None = None,
        source_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        has_text = bool(text and text.strip())
        has_file = file_bytes is not None
        if has_text == has_file:
            raise ValueError("Provide exactly one of `text` or `file`.")

        if has_file:
            document = extract_text_from_file(
                file_name=file_name or "upload.bin",
                file_bytes=file_bytes or b"",
                content_type=content_type,
                title=title,
            )
        else:
            document = normalize_text_input(text or "", title=title)

        return self._rag_service.ingest(
            document=document,
            source_id=source_id,
            title=title,
            metadata=metadata,
        )

    def ingest_file_path(
        self,
        *,
        file_path: str,
        title: str | None = None,
        source_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        path = Path(file_path).expanduser()
        if not path.exists() or not path.is_file():
            raise ValueError(f"file not found: {path}")
        return self.ingest_input(
            file_name=path.name,
            file_bytes=path.read_bytes(),
            title=title,
            source_id=source_id,
            metadata=metadata,
        )

    def search(self, *, query: str, limit: int = 5, source_id: str | None = None) -> dict[str, Any]:
        return self._rag_service.search(query=query, limit=limit, source_id=source_id)

    def list_sources(self, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        return self._rag_service.list_sources(limit=limit, offset=offset)

    def get_source(self, *, source_id: str) -> dict[str, Any]:
        return self._rag_service.get_source(source_id=source_id)

    def update_source(
        self,
        *,
        source_id: str,
        title: str | None = None,
        metadata: dict[str, Any] | None = None,
        replace_metadata: bool = False,
    ) -> dict[str, Any]:
        if title is None and metadata is None:
            raise ValueError("Provide at least one of `title` or `metadata`.")
        return self._rag_service.update_source(
            source_id=source_id,
            title=title,
            metadata=metadata,
            replace_metadata=replace_metadata,
        )

    def delete_source(self, *, source_id: str) -> dict[str, Any]:
        return self._rag_service.delete_source(source_id=source_id)


@lru_cache(maxsize=1)
def get_rag_application_service() -> RAGApplicationService:
    return RAGApplicationService()
