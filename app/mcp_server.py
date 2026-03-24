from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.rag_service import RAGServiceError, get_rag_service
from app.rag_text import TextExtractionError, extract_text_from_file, normalize_text_input

mcp = FastMCP("rag-backend", json_response=True)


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


def main() -> None:
    try:
        mcp.run(transport="stdio")
    except (RAGServiceError, TextExtractionError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
