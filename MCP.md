# MCP Guide

## Purpose

这个项目提供两层能力：

- `HTTP API`
  给用户、前端、脚本、后端服务调用
- `Project MCP`
  给 AI / Agent 调用

不要把这两个混为一谈。MCP 是 AI 接入层，不是业务 API 的替代品。

## Which MCP To Use

这里有两种 MCP：

### 1. Project MCP

项目自己的 MCP server，暴露的是业务级知识库能力：

- 文本/链接入库
- 文件入库
- 检索
- source 列表、详情、更新、删除

这层是推荐给 AI 使用的。

### 2. Qdrant MCP

官方 Qdrant MCP 暴露的是底层向量库能力。

它适合：

- 独立做记忆实验
- 直接操作某个 collection
- 调试底层向量存储

它不适合替代这个项目，因为它不知道：

- 文件上传
- OCR
- B 站 / 小红书 / 微信解析
- source_id 级别管理
- 你的业务鉴权和元数据规范

结论：

- AI 要用知识后端：优先用 `Project MCP`
- AI 要直接操作向量库：才考虑 `Qdrant MCP`

## Project MCP

### What It Exposes

项目 MCP server 的入口实现：

- `app/mcp_server.py`

启动后提供这些 tools：

- `rag_ingest_text`
- `rag_ingest_file`
- `rag_search`
- `rag_list_sources`
- `rag_get_source`
- `rag_update_source`
- `rag_delete_source`

### When AI Should Use It

- 用户说“记住这段话”时：`rag_ingest_text`
- 用户给链接让系统收录时：`rag_ingest_text`
- 用户给本地文件时：`rag_ingest_file`
- 用户问知识库里有没有相关内容时：`rag_search`
- 用户要查看某份资料详情时：`rag_get_source`
- 用户要修改资料标题或 metadata 时：`rag_update_source`
- 用户要删除某份资料时：`rag_delete_source`

### Start It

在项目根目录：

```bash
make mcp-run
```

等价命令：

```bash
uv run python -m app.mcp_server
```

### Required Environment

项目 MCP 依赖和 HTTP 服务共用同一套 `.env`：

- `QDRANT_URL`
- `QDRANT_API_KEY`
- `QDRANT_COLLECTION`
- `EMBEDDING_MODEL`
- `RAG_CHUNK_SIZE`
- `RAG_CHUNK_OVERLAP`

如果会走链接自动解析，还可能用到：

- `BILI_COOKIE`
- `XHS_COOKIES`
- `JINA_API_KEY`
- `WXOCR_WECHAT_DIR`
- `WXOCR_OCR_EXE`
- `WXOCR_MODULE_DIR`

### Tool Details

#### `rag_ingest_text`

用途：
- 存纯文本
- 存链接
- 存 BVID

参数：
- `text`: 必填。可以是纯文本、HTTP 链接、B 站 `BV...`
- `title`: 可选。覆盖自动标题
- `source_id`: 可选。自己指定资料 ID
- `metadata_json`: 可选。JSON object 字符串

行为：
- 如果 `text` 是普通文本，直接入库
- 如果 `text` 是链接，会自动按 provider 解析后再入库
- 返回值里会带 `metadata.source_summary`

#### `rag_ingest_file`

用途：
- 存本地文件

参数：
- `file_path`: 必填，本地文件路径
- `title`: 可选
- `source_id`: 可选
- `metadata_json`: 可选

支持：
- `txt`
- `md`
- `json`
- `csv`
- `pdf`
- `docx`
- 图片 OCR

#### `rag_search`

用途：
- 检索相关 chunks

参数：
- `query`: 必填
- `limit`: 可选，默认 `5`
- `source_id`: 可选，只查某一个 source

返回：
- 命中的 `chunk`
- 相似度分数
- `metadata`

#### `rag_list_sources`

用途：
- 列出当前 collection 里的 source 摘要

参数：
- `limit`
- `offset`

#### `rag_get_source`

用途：
- 读取某个 source 的详情

参数：
- `source_id`

返回：
- source 摘要
- 全部 chunks

#### `rag_update_source`

用途：
- 修改 source 标题或 metadata

参数：
- `source_id`
- `title`
- `metadata_json`
- `replace_metadata`

#### `rag_delete_source`

用途：
- 删除某个 source 下的全部 chunks

参数：
- `source_id`

## HTTP API vs MCP

推荐边界：

- 人和系统集成：用 HTTP API
- AI / Agent：用 MCP

HTTP API 仍然是正式业务边界，见：

- `README.md`
- `http://127.0.0.1:8000/docs`

对应的 RAG API：

- `POST /v1/rag/ingest`
- `POST /v1/rag/search`
- `GET /v1/rag/sources`
- `GET /v1/rag/sources/{source_id}`
- `PATCH /v1/rag/sources/{source_id}`
- `DELETE /v1/rag/sources/{source_id}`

## Codex Configuration Example

如果要把项目 MCP 配给 Codex，可以在 `~/.codex/config.toml` 里加：

```toml
[mcp_servers.rag_backend]
command = "uv"
args = ["run", "python", "-m", "app.mcp_server"]
cwd = "/Users/cr/Codes/chat/rag-backend"
```

如果希望显式覆盖环境变量，也可以写：

```toml
[mcp_servers.rag_backend]
command = "uv"
args = ["run", "python", "-m", "app.mcp_server"]
cwd = "/Users/cr/Codes/chat/rag-backend"

[mcp_servers.rag_backend.env]
QDRANT_URL = "http://localhost:6333"
QDRANT_API_KEY = "change-me-qdrant-api-key"
QDRANT_COLLECTION = "rag-backend-rag"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
```

## Qdrant MCP

官方 Qdrant MCP server：

- GitHub: https://github.com/qdrant/mcp-server-qdrant

它的能力更底层，主要是：

- `qdrant-store`
- `qdrant-find`

本地全局配置通常放在：

- `~/.codex/config.toml`

示例：

```toml
[mcp_servers.qdrant]
command = "uvx"
args = ["--from", "mcp-server-qdrant", "mcp-server-qdrant"]

[mcp_servers.qdrant.env]
QDRANT_URL = "http://localhost:6333"
QDRANT_API_KEY = "change-me-qdrant-api-key"
COLLECTION_NAME = "personal-agent-memory"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
```

说明：

- `personal-agent-memory` 是 Qdrant MCP 自己用的 collection
- 项目业务数据默认在 `.env` 的 `QDRANT_COLLECTION=rag-backend-rag`
- 两者分开是正常的

## Validation

### Validate Qdrant

```bash
make health
```

### Validate Project MCP Can Start

```bash
make mcp-run
```

### Validate HTTP API

```bash
make run
```

打开：

- `http://127.0.0.1:8000/docs`

## Suggested AI Prompt

如果你要给 AI 一段最小工具使用说明，可以直接用：

```text
你可以使用 rag-backend MCP 管理知识库。

规则：
- 用户要求记住文本、链接、B站、小红书、网页内容时，优先使用 rag_ingest_text
- 用户提供本地文件时，使用 rag_ingest_file
- 用户询问知识库内容时，先使用 rag_search
- 需要查看资料详情时，使用 rag_get_source
- 需要修改资料标题或 metadata 时，使用 rag_update_source
- 需要删除资料时，使用 rag_delete_source
- 不要直接操作底层 Qdrant，除非用户明确要求
```

## References

- MCP introduction: https://modelcontextprotocol.io/docs/getting-started/intro
- MCP architecture: https://modelcontextprotocol.io/docs/learn/architecture
- MCP specification: https://spec.modelcontextprotocol.io/
