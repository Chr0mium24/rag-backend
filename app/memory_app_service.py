from __future__ import annotations

from functools import lru_cache

from app.memory_service import MarkdownMemoryService, get_memory_service


class MemoryApplicationService:
    def __init__(self, memory_service: MarkdownMemoryService | None = None) -> None:
        self._memory_service = memory_service or get_memory_service()

    def get_core(self) -> dict:
        return self._memory_service.get_core_memory()

    def replace_core(self, *, content: str, title: str | None = None) -> dict:
        return self._memory_service.replace_core_memory(content=content, title=title)

    def append_core(self, *, content: str, heading: str | None = None) -> dict:
        return self._memory_service.append_core_memory(content=content, heading=heading)

    def list_sessions(self) -> dict:
        return self._memory_service.list_session_memories()

    def get_session(self, *, session_id: str) -> dict:
        return self._memory_service.get_session_memory(session_id=session_id)

    def replace_session(self, *, session_id: str, content: str, title: str | None = None) -> dict:
        return self._memory_service.replace_session_memory(
            session_id=session_id,
            content=content,
            title=title,
        )

    def append_session(self, *, session_id: str, content: str, heading: str | None = None) -> dict:
        return self._memory_service.append_session_memory(
            session_id=session_id,
            content=content,
            heading=heading,
        )

    def delete_session(self, *, session_id: str) -> dict:
        return self._memory_service.delete_session_memory(session_id=session_id)


@lru_cache(maxsize=1)
def get_memory_application_service() -> MemoryApplicationService:
    return MemoryApplicationService()
