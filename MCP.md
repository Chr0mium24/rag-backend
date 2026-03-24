# MCP Notes

## What MCP Is

MCP, or Model Context Protocol, is an open standard for connecting AI clients to external tools and data sources.

Official docs:

- MCP introduction: https://modelcontextprotocol.io/docs/getting-started/intro
- MCP architecture: https://modelcontextprotocol.io/docs/learn/architecture
- MCP specification: https://spec.modelcontextprotocol.io/

## Qdrant MCP

Official Qdrant MCP server:

- GitHub: https://github.com/qdrant/mcp-server-qdrant

Key points from the official Qdrant MCP docs:

- tools provided:
  - `qdrant-store`
  - `qdrant-find`
- supported transports:
  - `stdio`
  - `sse`
  - `streamable-http`
- default embedding model:
  - `sentence-transformers/all-MiniLM-L6-v2`

## Current Local Setup

Qdrant is running locally via Docker:

- URL: `http://localhost:6333`
- health check: `http://localhost:6333/healthz`

Codex can be configured globally with a `qdrant` MCP server using `stdio`.

Inspect it with:

```bash
codex mcp get qdrant
```

The global config lives at:

- `~/.codex/config.toml`

The current server config is equivalent to:

```toml
[mcp_servers.qdrant]
command = "uvx"
args = ["--from", "mcp-server-qdrant", "mcp-server-qdrant"]

[mcp_servers.qdrant.env]
QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "personal-agent-memory"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
```

`personal-agent-memory` 是 Qdrant MCP 侧默认 collection。
后端 RAG 服务默认使用 `.env` 里的 `QDRANT_COLLECTION=rag-backend-rag`，两者分开是正常的。

## Project MCP

这个项目自己也提供了一层薄 MCP server，暴露的是业务级 RAG 能力，而不是原始 Qdrant 操作。

启动方式：

```bash
make mcp-run
```

当前 MCP tools：

- `rag_ingest_text`
- `rag_ingest_file`
- `rag_search`
- `rag_list_sources`
- `rag_get_source`
- `rag_update_source`
- `rag_delete_source`

## Add Qdrant MCP To Codex

If you need to recreate the setup:

```bash
make setup-mcp
```

## Local Validation

### Validate Qdrant itself

```bash
make health
```

### Run Qdrant MCP in SSE mode for manual inspection

```bash
QDRANT_URL=http://localhost:6333 \
COLLECTION_NAME=personal-agent-memory \
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2 \
uvx --from mcp-server-qdrant mcp-server-qdrant --transport sse
```

Then test the endpoint:

```bash
curl -I http://127.0.0.1:8000/sse
```

Expected result:

- HTTP `200 OK`
- `content-type: text/event-stream`
