from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from urllib.parse import quote

import portalocker
import yaml

from adapters.common import get_env


class MemoryServiceError(RuntimeError):
    pass


@dataclass(slots=True)
class MemoryDocument:
    memory_type: str
    content: str
    path: str
    created_at: str | None
    updated_at: str | None
    session_id: str | None = None
    title: str | None = None


class MarkdownMemoryService:
    def __init__(self) -> None:
        root = (get_env("MARKDOWN_MEMORY_DIR", "memory") or "memory").strip() or "memory"
        self.root = Path(root)
        self.sessions_dir = self.root / "sessions"
        self.core_path = self.root / "core.md"
        self.root.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def get_core_memory(self) -> dict[str, Any]:
        return self._load_document(self.core_path, memory_type="core")

    def replace_core_memory(self, *, content: str, title: str | None = None) -> dict[str, Any]:
        existing = self._read_document(self.core_path, memory_type="core")
        metadata = {
            "memory_type": "core",
            "title": (title or existing.title or "Core Memory").strip() or "Core Memory",
            "created_at": existing.created_at or _now_iso(),
            "updated_at": _now_iso(),
        }
        self._write_document(self.core_path, metadata=metadata, content=content)
        return self.get_core_memory()

    def append_core_memory(self, *, content: str, heading: str | None = None) -> dict[str, Any]:
        return self._append_document(self.core_path, memory_type="core", content=content, heading=heading)

    def list_session_memories(self) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for path in sorted(self.sessions_dir.glob("*.md")):
            document = self._load_document(path, memory_type="session")
            items.append(
                {
                    "session_id": document["session_id"],
                    "title": document["title"] or document["session_id"],
                    "updated_at": document["updated_at"],
                    "created_at": document["created_at"],
                    "path": document["path"],
                    "preview": _preview(document["content"]),
                    "char_count": len(document["content"]),
                }
            )

        items.sort(key=lambda item: (item["updated_at"] or "", item["session_id"] or ""), reverse=True)
        return {"ok": True, "count": len(items), "items": items}

    def get_session_memory(self, *, session_id: str) -> dict[str, Any]:
        path = self._session_path(session_id)
        if not path.exists():
            raise MemoryServiceError(f"session memory not found: {session_id}")
        return self._load_document(path, memory_type="session")

    def replace_session_memory(self, *, session_id: str, content: str, title: str | None = None) -> dict[str, Any]:
        normalized_session_id = _require_session_id(session_id)
        path = self._session_path(normalized_session_id)
        existing = self._read_document(path, memory_type="session")
        metadata = {
            "memory_type": "session",
            "session_id": normalized_session_id,
            "title": (title or existing.title or normalized_session_id).strip() or normalized_session_id,
            "created_at": existing.created_at or _now_iso(),
            "updated_at": _now_iso(),
        }
        self._write_document(path, metadata=metadata, content=content)
        return self.get_session_memory(session_id=normalized_session_id)

    def append_session_memory(self, *, session_id: str, content: str, heading: str | None = None) -> dict[str, Any]:
        path = self._session_path(session_id)
        return self._append_document(path, memory_type="session", content=content, heading=heading, session_id=session_id)

    def delete_session_memory(self, *, session_id: str) -> dict[str, Any]:
        path = self._session_path(session_id)
        if not path.exists():
            raise MemoryServiceError(f"session memory not found: {session_id}")
        lock_path = path.with_suffix(f"{path.suffix}.lock")
        with portalocker.Lock(str(lock_path), timeout=5):
            path.unlink(missing_ok=False)
        return {"ok": True, "session_id": _require_session_id(session_id), "deleted": True}

    def _append_document(
        self,
        path: Path,
        *,
        memory_type: str,
        content: str,
        heading: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        normalized_content = content.strip()
        if not normalized_content:
            raise MemoryServiceError("memory content is empty")

        existing = self._read_document(path, memory_type=memory_type)
        next_content = existing.content.strip()
        addition = normalized_content
        if heading and heading.strip():
            addition = f"## {heading.strip()}\n\n{normalized_content}"
        if next_content:
            next_content = f"{next_content}\n\n{addition}\n"
        else:
            next_content = f"{addition}\n"

        effective_session_id = _require_session_id(session_id) if memory_type == "session" else None
        metadata = {
            "memory_type": memory_type,
            "title": (existing.title or effective_session_id or "Core Memory").strip() or "Core Memory",
            "created_at": existing.created_at or _now_iso(),
            "updated_at": _now_iso(),
        }
        if effective_session_id:
            metadata["session_id"] = effective_session_id
            metadata["title"] = existing.title or effective_session_id

        self._write_document(path, metadata=metadata, content=next_content)
        if memory_type == "session":
            return self.get_session_memory(session_id=effective_session_id or "")
        return self.get_core_memory()

    def _load_document(self, path: Path, *, memory_type: str) -> dict[str, Any]:
        document = self._read_document(path, memory_type=memory_type)
        return {
            "ok": True,
            "memory_type": document.memory_type,
            "session_id": document.session_id,
            "title": document.title,
            "content": document.content,
            "path": document.path,
            "created_at": document.created_at,
            "updated_at": document.updated_at,
            "char_count": len(document.content),
        }

    def _read_document(self, path: Path, *, memory_type: str) -> MemoryDocument:
        if not path.exists():
            return MemoryDocument(
                memory_type=memory_type,
                content="",
                path=str(path),
                title="Core Memory" if memory_type == "core" else None,
                session_id=None,
                created_at=None,
                updated_at=None,
            )

        raw = path.read_text(encoding="utf-8")
        metadata, content = _split_frontmatter(raw)
        session_id = None
        if memory_type == "session":
            session_id = str(metadata.get("session_id", "")).strip() or path.stem
        return MemoryDocument(
            memory_type=memory_type,
            content=content,
            path=str(path),
            title=str(metadata.get("title", "")).strip() or None,
            session_id=session_id,
            created_at=_string_or_none(metadata.get("created_at")),
            updated_at=_string_or_none(metadata.get("updated_at")),
        )

    def _write_document(self, path: Path, *, metadata: dict[str, Any], content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = path.with_suffix(f"{path.suffix}.lock")
        payload = _render_frontmatter(metadata, content)
        with portalocker.Lock(str(lock_path), timeout=5):
            with NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=str(path.parent)) as handle:
                handle.write(payload)
                temp_path = Path(handle.name)
            temp_path.replace(path)

    def _session_path(self, session_id: str) -> Path:
        normalized = _require_session_id(session_id)
        return self.sessions_dir / f"{quote(normalized, safe='._-')}.md"


@lru_cache(maxsize=1)
def get_memory_service() -> MarkdownMemoryService:
    return MarkdownMemoryService()


def _split_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    if not raw.startswith("---\n"):
        return {}, raw.strip()
    marker = "\n---\n"
    end_index = raw.find(marker, 4)
    if end_index == -1:
        return {}, raw.strip()
    frontmatter_raw = raw[4:end_index]
    body = raw[end_index + len(marker) :]
    parsed = yaml.safe_load(frontmatter_raw) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    return parsed, body.strip()


def _render_frontmatter(metadata: dict[str, Any], content: str) -> str:
    frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True).strip()
    body = content.rstrip()
    if body:
        body = f"{body}\n"
    return f"---\n{frontmatter}\n---\n\n{body}"


def _require_session_id(session_id: str | None) -> str:
    value = str(session_id or "").strip()
    if not value:
        raise MemoryServiceError("session_id is empty")
    return value


def _preview(content: str, limit: int = 140) -> str:
    compact = " ".join(content.split())
    if len(compact) <= limit:
        return compact
    return f"{compact[: limit - 1].rstrip()}…"


def _string_or_none(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
