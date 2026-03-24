from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from adapters.common import get_env
from app.memory_service import MarkdownMemoryService, MemoryServiceError
from app.rag_service import RAGServiceError, get_rag_service
from app.rag_text import TextExtractionError, extract_text_from_file, normalize_text_input

mcp = FastMCP(
    "rag-backend",
    instructions=(
        "Use this server for project knowledge ingestion, retrieval, and markdown-based memory management. "
        "RAG tools are for durable knowledge, while memory tools are for compact core/session markdown context."
    ),
    host=(get_env("MCP_HOST", "127.0.0.1") or "127.0.0.1"),
    port=int((get_env("MCP_PORT", "8001") or "8001").strip() or "8001"),
    streamable_http_path="/",
    json_response=True,
)

memory_service = MarkdownMemoryService()


@mcp.tool()
def rag_ingest_text(
    text: str,
    title: str | None = None,
    source_id: str | None = None,
    metadata_json: str | None = None,
) -> dict[str, Any]:
    """Ingest plain text or a routed URL/BVID into the RAG collection."""
    metadata = _parse_metadata_json(metadata_json)
    document = normalize_text_input(text, title=title)
    return get_rag_service().ingest(
        document=document,
        source_id=source_id,
        title=title,
        metadata=metadata,
    )


@mcp.tool()
def rag_ingest_file(
    file_path: str,
    title: str | None = None,
    source_id: str | None = None,
    metadata_json: str | None = None,
) -> dict[str, Any]:
    """Ingest a local file path into the RAG collection."""
    path = Path(file_path).expanduser()
    if not path.exists() or not path.is_file():
        raise ValueError(f"file not found: {path}")

    metadata = _parse_metadata_json(metadata_json)
    document = extract_text_from_file(
        file_name=path.name,
        file_bytes=path.read_bytes(),
        title=title,
    )
    return get_rag_service().ingest(
        document=document,
        source_id=source_id,
        title=title,
        metadata=metadata,
    )


@mcp.tool()
def rag_search(query: str, limit: int = 5, source_id: str | None = None) -> dict[str, Any]:
    """Search ingested chunks from the RAG collection."""
    return get_rag_service().search(query=query, limit=limit, source_id=source_id)


@mcp.tool()
def rag_list_sources(limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """List source-level records currently stored in the RAG collection."""
    return get_rag_service().list_sources(limit=limit, offset=offset)


@mcp.tool()
def rag_get_source(source_id: str) -> dict[str, Any]:
    """Get one stored source and all of its chunks."""
    return get_rag_service().get_source(source_id=source_id)


@mcp.tool()
def rag_update_source(
    source_id: str,
    title: str | None = None,
    metadata_json: str | None = None,
    replace_metadata: bool = False,
) -> dict[str, Any]:
    """Update source title or metadata for all chunks under a source_id."""
    if title is None and metadata_json is None:
        raise ValueError("provide at least one of title or metadata_json")

    return get_rag_service().update_source(
        source_id=source_id,
        title=title,
        metadata=_parse_metadata_json(metadata_json),
        replace_metadata=replace_metadata,
    )


@mcp.tool()
def rag_delete_source(source_id: str) -> dict[str, Any]:
    """Delete all chunks that belong to one source_id."""
    return get_rag_service().delete_source(source_id=source_id)


@mcp.tool()
def memory_get_core() -> dict[str, Any]:
    """Read the markdown core memory document."""
    return memory_service.get_core_memory()


@mcp.tool()
def memory_replace_core(content: str, title: str | None = None) -> dict[str, Any]:
    """Replace the full markdown core memory document."""
    return memory_service.replace_core_memory(content=content, title=title)


@mcp.tool()
def memory_append_core(content: str, heading: str | None = None) -> dict[str, Any]:
    """Append a markdown note to core memory, optionally under a heading."""
    return memory_service.append_core_memory(content=content, heading=heading)


@mcp.tool()
def memory_list_sessions() -> dict[str, Any]:
    """List all markdown session memories."""
    return memory_service.list_session_memories()


@mcp.tool()
def memory_get_session(session_id: str) -> dict[str, Any]:
    """Read one markdown session memory document."""
    return memory_service.get_session_memory(session_id=session_id)


@mcp.tool()
def memory_replace_session(session_id: str, content: str, title: str | None = None) -> dict[str, Any]:
    """Replace the full markdown memory document for one session."""
    return memory_service.replace_session_memory(
        session_id=session_id,
        content=content,
        title=title,
    )


@mcp.tool()
def memory_append_session(session_id: str, content: str, heading: str | None = None) -> dict[str, Any]:
    """Append a markdown note to one session memory, optionally under a heading."""
    return memory_service.append_session_memory(
        session_id=session_id,
        content=content,
        heading=heading,
    )


@mcp.tool()
def memory_delete_session(session_id: str) -> dict[str, Any]:
    """Delete one markdown session memory document."""
    return memory_service.delete_session_memory(session_id=session_id)


def _parse_metadata_json(raw: str | None) -> dict[str, Any]:
    if raw is None or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:  # noqa: PERF203
        raise ValueError("metadata_json must be valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("metadata_json must decode to an object")
    return data


def get_streamable_http_mcp_app():
    return mcp.streamable_http_app()


@asynccontextmanager
async def streamable_http_mcp_lifespan():
    get_streamable_http_mcp_app()
    async with mcp.session_manager.run():
        yield


def main() -> None:
    transport = (get_env("MCP_TRANSPORT", "stdio") or "stdio").strip() or "stdio"
    try:
        mcp.run(transport=transport)
    except (RAGServiceError, TextExtractionError, MemoryServiceError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
