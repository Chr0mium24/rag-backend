# RAG Backend

面向 AI 和业务系统的知识后端。负责文本/文件入库、检索、source 级增删查改，并提供 B 站 / 小红书 / 微信 / OCR 等文本提取能力。

## 1. 环境准备

要求：
- Python `>=3.11`
- `uv` 已安装

安装依赖：

```bash
uv sync
```

如果需要本地 Qdrant：

```bash
make up
```

说明：
- `Qdrant` 默认只绑定到 `127.0.0.1:6333/6334`，用于本机调试和 API 容器访问，不建议直接对公网开放。

如果想直接把 API + UI 跑成容器：

```bash
make up-all
```

## 2. 配置

1. 复制示例配置：

```bash
cp .env.example .env
```

2. 编辑 `.env`（至少配置以下项）：
- `APP_API_KEYS`：服务鉴权 key（可多个，逗号分隔）
- `WXOCR_SERVER_URL`：本地 `wxocr` HTTP 服务地址，默认 `http://127.0.0.1:8080/ocr`
- `XHS_COOKIES`
- `BILI_COOKIE`
- `JINA_API_KEY`（如需 Jina）
- `QDRANT_URL` / `QDRANT_API_KEY` / `QDRANT_COLLECTION`
- `EMBEDDING_MODEL`（默认 `sentence-transformers/all-MiniLM-L6-v2`）
- `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP`（可选）

3. 非敏感 provider 配置在：
- `config/adapters.json`（如 `wechat.base_url`, `jina.base_url`）

## 2.1 本地 OCR（wxocr，Linux）

项目现在不再调用远程 OCR API，OCR 走本地 `wxocr` 服务。

代码侧只依赖：

- `WXOCR_SERVER_URL`

也就是说，这个仓库不会去修改 `vendors/wechat-ocr` 里的源文件，只会把它当本地依赖能力来消费。

Linux/WSL 下通常需要准备的是：

- `libwcocr.so`
- `wxocr` 可执行文件，一般类似 `/opt/wechat/wxocr`
- WeChat runtime 目录，一般类似 `/opt/wechat`

如果你已经把 `wcocr-server` 单独跑起来了，这个项目只需要知道它的地址，不需要额外把 `dll` 放进 Python 项目里。

一个典型的 Linux 启动方式类似：

```bash
cd vendors/wechat-ocr/wcocr-server
cargo build --release

WCOCR_LIB_PATH=/path/to/libwcocr.so \
./target/release/wcocr-server \
  --ocr-exe /opt/wechat/wxocr \
  --wechat-dir /opt/wechat \
  --port 8080
```

然后在项目 `.env` 里配置：

```bash
WXOCR_SERVER_URL=http://127.0.0.1:8080/ocr
```

注意：

- 在你当前这台 Linux/WSL 机器上，一般不是补 `wxocr.dll`。
- `wxocr.dll` 是 Windows 侧常见产物；Linux 下更关键的是 `libwcocr.so` 和对应运行时路径。
- 如果以后你希望这个仓库直接帮你拉起 `wcocr-server`，那是下一步的事情；当前 adapter 假设服务已经在本地运行。

## 3. 启动服务

```bash
uv run python -m uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload
```

或直接：

```bash
make run
```

启动后：
- API 文档：`http://127.0.0.1:8000/docs`
- 前端页面：`http://127.0.0.1:8000/ui`
- 健康检查：`http://127.0.0.1:8000/healthz`
- MCP（挂载在同一服务）：`http://127.0.0.1:8000/mcp/`

如果要给 AI 走 MCP：

```bash
make mcp-run
```

MCP 接入说明见：

- `MCP.md`

### 前端说明（调试用）

- 前端源码目录：`frontend/`
- 总览页：`frontend/index.html`
- 入库页：`frontend/ingest.html`
- 检索页：`frontend/search.html`
- Sources 管理页：`frontend/sources.html`
- 共享前端模块：`frontend/js/api.js`、`frontend/js/shared.js`
- 分页入口脚本：`frontend/js/home.js`、`frontend/js/ingest.js`、`frontend/js/search.js`、`frontend/js/sources.js`
- 不需要单独启动前端 dev server，跟随 FastAPI 一起由后端静态挂载（`/ui`）。
- 前端主要调用的是 RAG 路由：`/v1/rag/ingest`、`/v1/rag/search`、`/v1/rag/sources/*`。

常见前端改动流程：
1. 启动后端（上面的 `uvicorn` 命令）。
2. 修改对应页面文件或 `frontend/js/*.js`。
3. 浏览器刷新 `http://127.0.0.1:8000/ui` 查看效果。

当前 UI 的功能边界：
- `/ui/ingest.html`：文本、链接、文件入库
- `/ui/search.html`：语义检索
- `/ui/sources.html`：source 列表、详情、更新、删除

## 4. 接口示例

小红书收藏初始化（收藏作品）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/xhs/user/collects" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"user_url":"https://www.xiaohongshu.com/user/profile/<uid>?xsec_token=<token>&xsec_source=pc_user","limit":200}'
```

小红书点赞初始化（点赞作品）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/xhs/user/likes" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"user_url":"https://www.xiaohongshu.com/user/profile/<uid>?xsec_token=<token>&xsec_source=pc_user","limit":200}'
```

B 站作者增量抓取：

```bash
curl -X POST "http://127.0.0.1:8000/v1/bili/author/videos" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"mid_or_url":"https://space.bilibili.com/2","page":1,"page_size":20,"order":"pubdate"}'
```

B 站收藏夹初始化（先取收藏夹列表）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/bili/favorites/folders" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"mid_or_url":"https://space.bilibili.com/2"}'
```

B 站收藏夹内容抓取（按 media_id）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/bili/favorites/content" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"media_id":1626035955,"page":1,"page_size":20,"order":"mtime"}'
```

通过 API 设置/查看 Cookie（运行时生效）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/config/cookies" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"provider":"xhs","cookie":"a=1; b=2; ..."}'

curl -X GET "http://127.0.0.1:8000/v1/config/cookies" \
  -H "X-API-Key: your_service_key"

curl -X GET "http://127.0.0.1:8000/v1/config/cookies/validate" \
  -H "X-API-Key: your_service_key"

curl -X GET "http://127.0.0.1:8000/v1/config/cookies/validate?provider=bili" \
  -H "X-API-Key: your_service_key"

curl -X POST "http://127.0.0.1:8000/v1/config/cookies/login" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"provider":"bili","cookie":"SESSDATA=...; bili_jct=...; ..."}'
```

单条抓取（XHS 笔记）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/xhs/note" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"note_url":"https://www.xiaohongshu.com/explore/<note_id>?xsec_token=<token>&xsec_source=pc_user"}'
```

RAG 入库（纯文本，`multipart/form-data`）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/ingest" \
  -H "X-API-Key: your_service_key" \
  -F 'text=这里是一段要写入 RAG 的文本' \
  -F 'title=manual-note' \
  -F 'source_id=note-001'
```

RAG 入库（文件自动转文本，支持 `txt/md/json/csv/pdf/docx/图片 OCR`）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/ingest" \
  -H "X-API-Key: your_service_key" \
  -F 'file=@./mytest/image.png' \
  -F 'title=ocr-image'
```

RAG 检索：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/search" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"query":"图片里写了什么","limit":5}'
```

RAG source 列表：

```bash
curl -X GET "http://127.0.0.1:8000/v1/rag/sources?limit=20&offset=0" \
  -H "X-API-Key: your_service_key"
```

RAG source 详情：

```bash
curl -X GET "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "X-API-Key: your_service_key"
```

RAG source 更新：

```bash
curl -X PATCH "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"title":"updated-title","metadata":{"tag":"manual"},"replace_metadata":false}'
```

RAG source 删除：

```bash
curl -X DELETE "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "X-API-Key: your_service_key"
```

调试用统一路由（不建议业务依赖）：

```bash
curl -X POST "http://127.0.0.1:8000/debug/v1/process_text" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"text":"BV1KtFzzqEUG"}'
```

## 5. 常见问题

- `401 Unauthorized`：检查 `X-API-Key` 和 `.env` 的 `APP_API_KEYS` 是否匹配。
- `503 Service auth not configured`：未配置 `APP_API_KEYS`。
- 上传文件报 multipart 错误：执行 `uv sync` 安装依赖后重试。
- RAG 首次入库较慢：需要首次下载 embedding 模型到本地缓存。

## 6. 本地工具

- `Makefile`：统一了 `make up`、`make down`、`make health`、`make run`、`make mcp-run`、`make setup-mcp`
- `docker-compose.yml`：启动带 API key 的本地 Qdrant
- `scripts/check-health.sh`：检查本地 Qdrant 健康状态
- `scripts/setup-codex-mcp.sh`：向 `~/.codex/config.toml` 追加 Qdrant MCP 配置
- `MCP.md`：Qdrant MCP 和项目 MCP 说明
