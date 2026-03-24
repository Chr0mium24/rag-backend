from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from mcp.server.fastmcp import FastMCP

from adapters.common import get_env
from app.json_utils import parse_json_object
from app.memory_app_service import get_memory_application_service
from app.memory_service import MemoryServiceError
from app.rag_app_service import get_rag_application_service
from app.rag_service import RAGServiceError
from app.rag_text import TextExtractionError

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


@mcp.tool()
def rag_ingest_text(
    text: str,
    title: str | None = None,
    source_id: str | None = None,
    metadata_json: str | None = None,
) -> dict[str, Any]:
    """Ingest plain text or a routed URL/BVID into the RAG collection."""
    metadata = parse_json_object(metadata_json, field_name="metadata_json")
    return get_rag_application_service().ingest_input(
        text=text,
        title=title,
        source_id=source_id,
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
    metadata = parse_json_object(metadata_json, field_name="metadata_json")
    return get_rag_application_service().ingest_file_path(
        file_path=file_path,
        title=title,
        source_id=source_id,
        metadata=metadata,
    )


@mcp.tool()
def rag_search(query: str, limit: int = 5, source_id: str | None = None) -> dict[str, Any]:
    """Search ingested chunks from the RAG collection."""
    return get_rag_application_service().search(query=query, limit=limit, source_id=source_id)


@mcp.tool()
def rag_list_sources(limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """List source-level records currently stored in the RAG collection."""
    return get_rag_application_service().list_sources(limit=limit, offset=offset)


@mcp.tool()
def rag_get_source(source_id: str) -> dict[str, Any]:
    """Get one stored source and all of its chunks."""
    return get_rag_application_service().get_source(source_id=source_id)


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

    return get_rag_application_service().update_source(
        source_id=source_id,
        title=title,
        metadata=parse_json_object(metadata_json, field_name="metadata_json"),
        replace_metadata=replace_metadata,
    )


@mcp.tool()
def rag_delete_source(source_id: str) -> dict[str, Any]:
    """Delete all chunks that belong to one source_id."""
    return get_rag_application_service().delete_source(source_id=source_id)


@mcp.tool()
def memory_get_core() -> dict[str, Any]:
    """Read the markdown core memory document."""
    return get_memory_application_service().get_core()


@mcp.tool()
def memory_replace_core(content: str, title: str | None = None) -> dict[str, Any]:
    """Replace the full markdown core memory document."""
    return get_memory_application_service().replace_core(content=content, title=title)


@mcp.tool()
def memory_append_core(content: str, heading: str | None = None) -> dict[str, Any]:
    """Append a markdown note to core memory, optionally under a heading."""
    return get_memory_application_service().append_core(content=content, heading=heading)


@mcp.tool()
def memory_list_sessions() -> dict[str, Any]:
    """List all markdown session memories."""
    return get_memory_application_service().list_sessions()


@mcp.tool()
def memory_get_session(session_id: str) -> dict[str, Any]:
    """Read one markdown session memory document."""
    return get_memory_application_service().get_session(session_id=session_id)


@mcp.tool()
def memory_replace_session(session_id: str, content: str, title: str | None = None) -> dict[str, Any]:
    """Replace the full markdown memory document for one session."""
    return get_memory_application_service().replace_session(
        session_id=session_id,
        content=content,
        title=title,
    )


@mcp.tool()
def memory_append_session(session_id: str, content: str, heading: str | None = None) -> dict[str, Any]:
    """Append a markdown note to one session memory, optionally under a heading."""
    return get_memory_application_service().append_session(
        session_id=session_id,
        content=content,
        heading=heading,
    )


@mcp.tool()
def memory_delete_session(session_id: str) -> dict[str, Any]:
    """Delete one markdown session memory document."""
    return get_memory_application_service().delete_session(session_id=session_id)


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
