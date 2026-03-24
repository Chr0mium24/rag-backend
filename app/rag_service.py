from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property, lru_cache
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from llama_index.embeddings.fastembed import FastEmbedEmbedding
from qdrant_client import QdrantClient, models

from adapters.common import get_env
from app.rag_text import ExtractedDocument, chunk_text


class RAGServiceError(RuntimeError):
    pass


@dataclass(slots=True)
class RAGSearchHit:
    id: str
    score: float
    chunk: str
    metadata: dict[str, Any]


class RAGService:
    def __init__(self) -> None:
        self.qdrant_url = get_env("QDRANT_URL", "http://localhost:6333") or "http://localhost:6333"
        self.qdrant_api_key = (get_env("QDRANT_API_KEY", "") or "").strip() or None
        self.collection_name = get_env("QDRANT_COLLECTION", "rag-backend-rag") or "rag-backend-rag"
        self.embedding_model = (
            get_env("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
            or "sentence-transformers/all-MiniLM-L6-v2"
        )
        self.chunk_size = _int_env("RAG_CHUNK_SIZE", 800)
        self.chunk_overlap = _int_env("RAG_CHUNK_OVERLAP", 120)
        self._client = QdrantClient(
            url=self.qdrant_url,
            api_key=self.qdrant_api_key,
            timeout=30,
        )

    def ingest(
        self,
        *,
        document: ExtractedDocument,
        source_id: str | None = None,
        title: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._ensure_collection()

        source_id = (source_id or "").strip() or str(uuid4())
        effective_title = (title or document.title or source_id).strip()
        chunks = chunk_text(
            document.content,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )
        if not chunks:
            raise RAGServiceError("no chunks produced from document")

        merged_metadata = _sanitize_payload({**document.metadata, **(metadata or {})})
        payload_base = {
            "source_id": source_id,
            "title": effective_title,
            "source_type": document.source_type,
            "source_metadata": merged_metadata,
        }

        source_filter = _source_selector(source_id)
        self._client.delete(
            collection_name=self.collection_name,
            points_selector=source_filter,
            wait=True,
        )

        embeddings = self._embedding.get_text_embedding_batch(chunks, show_progress=False)
        points: list[models.PointStruct] = []

        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            chunk_id = str(uuid5(NAMESPACE_URL, f"{source_id}:{index}:{chunk}"))
            points.append(
                models.PointStruct(
                    id=chunk_id,
                    vector=embedding,
                    payload={
                        **payload_base,
                        "document": chunk,
                        "chunk_index": index,
                        "chunk_count": len(chunks),
                        "char_count": len(chunk),
                    },
                )
            )

        self._client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

        return {
            "ok": True,
            "source_id": source_id,
            "collection": self.collection_name,
            "title": effective_title,
            "source_type": document.source_type,
            "metadata": merged_metadata,
            "chunk_count": len(chunks),
            "content_length": len(document.content),
            "embedding_model": self.embedding_model,
        }

    def search(self, *, query: str, limit: int = 5, source_id: str | None = None) -> dict[str, Any]:
        self._ensure_collection()
        normalized_query = query.strip()
        if not normalized_query:
            raise RAGServiceError("query is empty")

        query_vector = self._embedding.get_query_embedding(normalized_query)
        response = self._client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=_source_filter(source_id) if source_id else None,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )

        hits = [
            RAGSearchHit(
                id=str(point.id),
                score=float(point.score or 0.0),
                chunk=str((point.payload or {}).get("document", "")),
                metadata=_project_chunk_metadata(point.payload or {}),
            )
            for point in response.points
        ]

        return {
            "ok": True,
            "collection": self.collection_name,
            "query": normalized_query,
            "limit": limit,
            "count": len(hits),
            "items": [
                {
                    "id": item.id,
                    "score": item.score,
                    "chunk": item.chunk,
                    "metadata": item.metadata,
                }
                for item in hits
            ],
        }

    def list_sources(self, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        self._ensure_collection()
        if limit <= 0:
            raise RAGServiceError("limit must be positive")
        if offset < 0:
            raise RAGServiceError("offset must be non-negative")

        summaries = self._collect_source_summaries()
        items = summaries[offset : offset + limit]
        next_offset = offset + len(items)

        return {
            "ok": True,
            "collection": self.collection_name,
            "limit": limit,
            "offset": offset,
            "count": len(items),
            "total": len(summaries),
            "next_offset": next_offset if next_offset < len(summaries) else None,
            "items": items,
        }

    def get_source(self, *, source_id: str) -> dict[str, Any]:
        self._ensure_collection()
        normalized_source_id = _require_source_id(source_id)
        records = self._scroll_source_records(normalized_source_id)
        if not records:
            raise RAGServiceError(f"source not found: {normalized_source_id}")

        ordered_records = sorted(records, key=lambda item: int((item.payload or {}).get("chunk_index", 0)))
        summary = _record_to_source_summary(ordered_records[0], chunk_count=len(ordered_records))
        return {
            "ok": True,
            "collection": self.collection_name,
            "item": {
                **summary,
                "chunks": [
                    {
                        "id": str(record.id),
                        "chunk_index": int((record.payload or {}).get("chunk_index", 0)),
                        "char_count": int((record.payload or {}).get("char_count", 0)),
                        "text": str((record.payload or {}).get("document", "")),
                    }
                    for record in ordered_records
                ],
            },
        }

    def update_source(
        self,
        *,
        source_id: str,
        title: str | None = None,
        metadata: dict[str, Any] | None = None,
        replace_metadata: bool = False,
    ) -> dict[str, Any]:
        self._ensure_collection()
        normalized_source_id = _require_source_id(source_id)
        records = self._scroll_source_records(normalized_source_id)
        if not records:
            raise RAGServiceError(f"source not found: {normalized_source_id}")

        current_summary = _record_to_source_summary(records[0], chunk_count=len(records))
        next_title = (title or "").strip() or current_summary["title"]
        current_metadata = current_summary["metadata"]
        next_metadata = _sanitize_payload(metadata or {})
        if not replace_metadata:
            next_metadata = {**current_metadata, **next_metadata}

        self._client.set_payload(
            collection_name=self.collection_name,
            payload={
                "title": next_title,
                "source_metadata": next_metadata,
            },
            points=_source_selector(normalized_source_id),
            wait=True,
        )
        return self.get_source(source_id=normalized_source_id)

    def delete_source(self, *, source_id: str) -> dict[str, Any]:
        self._ensure_collection()
        normalized_source_id = _require_source_id(source_id)
        count_result = self._client.count(
            collection_name=self.collection_name,
            count_filter=_source_filter(normalized_source_id),
            exact=True,
        )
        deleted_points = int(count_result.count or 0)
        if deleted_points == 0:
            raise RAGServiceError(f"source not found: {normalized_source_id}")

        self._client.delete(
            collection_name=self.collection_name,
            points_selector=_source_selector(normalized_source_id),
            wait=True,
        )
        return {
            "ok": True,
            "collection": self.collection_name,
            "source_id": normalized_source_id,
            "deleted_points": deleted_points,
        }

    def _ensure_collection(self) -> None:
        if self._client.collection_exists(self.collection_name):
            self._validate_collection_vector_size()
            return
        self._client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=self._embedding_dimension,
                distance=models.Distance.COSINE,
            ),
        )

    @cached_property
    def _embedding(self) -> FastEmbedEmbedding:
        return FastEmbedEmbedding(model_name=self.embedding_model)

    @cached_property
    def _embedding_dimension(self) -> int:
        return len(self._embedding.get_text_embedding("dimension probe"))

    def _validate_collection_vector_size(self) -> None:
        collection_info = self._client.get_collection(self.collection_name)
        vectors_config = collection_info.config.params.vectors
        if isinstance(vectors_config, dict):
            raise RAGServiceError("named vectors are not supported by the current RAG collection")
        actual_size = int(vectors_config.size)
        if actual_size != self._embedding_dimension:
            raise RAGServiceError(
                "existing Qdrant collection vector size "
                f"({actual_size}) does not match embedding model '{self.embedding_model}' "
                f"dimension ({self._embedding_dimension})"
            )

    def _collect_source_summaries(self) -> list[dict[str, Any]]:
        seen: dict[str, dict[str, Any]] = {}
        offset: int | str | None = None

        while True:
            records, offset = self._client.scroll(
                collection_name=self.collection_name,
                limit=128,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for record in records:
                payload = record.payload or {}
                source_id = str(payload.get("source_id", "")).strip()
                if not source_id or source_id in seen:
                    continue
                seen[source_id] = _record_to_source_summary(record)
            if offset is None:
                break

        return sorted(seen.values(), key=lambda item: (item["title"], item["source_id"]))

    def _scroll_source_records(self, source_id: str) -> list[models.Record]:
        records: list[models.Record] = []
        offset: int | str | None = None

        while True:
            page, offset = self._client.scroll(
                collection_name=self.collection_name,
                scroll_filter=_source_filter(source_id),
                limit=128,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            records.extend(page)
            if offset is None:
                break
        return records


@lru_cache(maxsize=1)
def get_rag_service() -> RAGService:
    return RAGService()


def _source_filter(source_id: str | None) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(
                key="source_id",
                match=models.MatchValue(value=(source_id or "").strip()),
            )
        ]
    )


def _source_selector(source_id: str | None) -> models.FilterSelector:
    return models.FilterSelector(filter=_source_filter(source_id))


def _require_source_id(source_id: str) -> str:
    normalized_source_id = source_id.strip()
    if not normalized_source_id:
        raise RAGServiceError("source_id is empty")
    return normalized_source_id


def _int_env(name: str, default: int) -> int:
    raw = (get_env(name, str(default)) or str(default)).strip()
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _sanitize_payload(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _sanitize_payload(item)
            for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [_sanitize_payload(item) for item in value if item is not None]
    if isinstance(value, tuple):
        return [_sanitize_payload(item) for item in value if item is not None]
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _canonical_source_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    nested = payload.get("source_metadata")
    if isinstance(nested, dict):
        return _sanitize_payload(nested)

    reserved = {
        "source_id",
        "title",
        "source_type",
        "document",
        "chunk_index",
        "chunk_count",
        "char_count",
        "source_metadata",
    }
    return {
        str(key): _sanitize_payload(value)
        for key, value in payload.items()
        if key not in reserved and value is not None
    }


def _project_chunk_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_id": str(payload.get("source_id", "")),
        "title": str(payload.get("title", "")),
        "source_type": str(payload.get("source_type", "")),
        "chunk_index": int(payload.get("chunk_index", 0) or 0),
        "chunk_count": int(payload.get("chunk_count", 0) or 0),
        "char_count": int(payload.get("char_count", 0) or 0),
        "source_metadata": _canonical_source_metadata(payload),
    }


def _record_to_source_summary(record: models.Record, *, chunk_count: int | None = None) -> dict[str, Any]:
    payload = record.payload or {}
    detected_chunk_count = chunk_count if chunk_count is not None else int(payload.get("chunk_count", 0) or 0)
    return {
        "source_id": str(payload.get("source_id", "")),
        "title": str(payload.get("title", "")),
        "source_type": str(payload.get("source_type", "")),
        "chunk_count": detected_chunk_count,
        "metadata": _canonical_source_metadata(payload),
    }
