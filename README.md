# RAG Backend

面向 AI 和业务系统的知识后端，提供：
- RAG 文本和文件入库
- 语义检索
- source 级列表、详情、更新、删除
- B 站 / 小红书 / 微信 / Jina / OCR 文本提取
- HTTP API、前端 UI、MCP

## 1. 环境准备

要求：
- Python `>=3.11`
- `uv`
- Docker

安装依赖：

```bash
uv sync
```

## 2. 配置

复制配置文件：

```bash
cp .env.example .env
```

常用配置项：
- `APP_API_KEYS`：服务鉴权 key，可多个，逗号分隔
- `QDRANT_URL`
- `QDRANT_API_KEY`
- `QDRANT_COLLECTION`
- `EMBEDDING_MODEL`
- `RAG_CHUNK_SIZE`
- `RAG_CHUNK_OVERLAP`
- `XHS_COOKIES`
- `BILI_COOKIE`
- `JINA_API_KEY`
- `WXOCR_WECHAT_DIR`
- `WXOCR_OCR_EXE`
- `WXOCR_MODULE_DIR`

provider 基础配置在 [config/adapters.json](/home/cr/codes/rag-backend/config/adapters.json)。

## 3. 本地 OCR

Linux 下 OCR 使用本地 `wxocr` 运行时和 `wcocr` Python 扩展。

一键准备：

```bash
./scripts/rag.sh wxocr-setup
```

这会完成：
- 解压 Linux WeChat OCR 运行时到 `.wxocr-runtime/opt/wechat`
- 编译 `wcocr` 扩展到 `.wxocr-build`

对应 `.env` 配置：

```bash
WXOCR_WECHAT_DIR=.wxocr-runtime/opt/wechat
WXOCR_OCR_EXE=.wxocr-runtime/opt/wechat/wxocr
WXOCR_MODULE_DIR=.wxocr-build
```

快速测试：

```bash
./scripts/rag.sh wxocr-test
```

## 4. 启动服务

推荐直接使用统一脚本：

```bash
./scripts/rag.sh start
./scripts/rag.sh status
./scripts/rag.sh stop
```

`start` 会启动：
- `Qdrant` Docker 容器
- 宿主机后台 API 进程
- 前端 UI
- HTTP MCP 挂载服务

运行地址：
- API 文档：`http://127.0.0.1:8000/docs`
- 前端 UI：`http://127.0.0.1:8000/ui`
- 健康检查：`http://127.0.0.1:8000/healthz`
- MCP：`http://127.0.0.1:8000/mcp/`

日志和运行信息：
- API 日志：`logs/rag-backend-api.log`
- PID：`.run/rag-backend-api.pid`
- Qdrant：`127.0.0.1:6333` / `127.0.0.1:6334`

也可以使用 Makefile：

```bash
make bg-up
make bg-status
make bg-down
```

前台开发模式：

```bash
make run
```

独立 MCP：

```bash
make mcp-run
```

## 5. 前端页面

前端位于 [frontend](/home/cr/codes/rag-backend/frontend)，页面包括：
- 总览页：`/ui`
- 入库页：`/ui/ingest.html`
- 检索页：`/ui/search.html`
- Sources 管理页：`/ui/sources.html`

主要功能：
- 文本、链接、文件入库
- 检索查询
- source 列表、详情、更新、删除
- 来源链接跳转

## 6. 主要接口

### Provider

小红书笔记：

```bash
curl -X POST "http://127.0.0.1:8000/v1/xhs/note" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"note_url":"https://www.xiaohongshu.com/explore/<note_id>?xsec_token=<token>&xsec_source=pc_user"}'
```

B 站作者视频：

```bash
curl -X POST "http://127.0.0.1:8000/v1/bili/author/videos" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"mid_or_url":"https://space.bilibili.com/2","page":1,"page_size":20,"order":"pubdate"}'
```

OCR 文件：

```bash
curl -X POST "http://127.0.0.1:8000/v1/ocr/file" \
  -H "X-API-Key: your_service_key" \
  -F 'file=@./mytest/image.png'
```

### RAG

文本入库：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/ingest" \
  -H "X-API-Key: your_service_key" \
  -F 'text=这里是一段要写入 RAG 的文本' \
  -F 'title=manual-note' \
  -F 'source_id=note-001'
```

文件入库：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/ingest" \
  -H "X-API-Key: your_service_key" \
  -F 'file=@./mytest/image.png' \
  -F 'title=ocr-image'
```

检索：

```bash
curl -X POST "http://127.0.0.1:8000/v1/rag/search" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"query":"图片里写了什么","limit":5}'
```

source 列表：

```bash
curl -X GET "http://127.0.0.1:8000/v1/rag/sources?limit=20&offset=0" \
  -H "X-API-Key: your_service_key"
```

source 详情：

```bash
curl -X GET "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "X-API-Key: your_service_key"
```

source 更新：

```bash
curl -X PATCH "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"title":"updated-title","metadata":{"tag":"manual"},"replace_metadata":false}'
```

source 删除：

```bash
curl -X DELETE "http://127.0.0.1:8000/v1/rag/sources/note-001" \
  -H "X-API-Key: your_service_key"
```

### Cookie 管理

设置 Cookie：

```bash
curl -X POST "http://127.0.0.1:8000/v1/config/cookies" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"provider":"xhs","cookie":"a=1; b=2; ..."}'
```

查看 Cookie：

```bash
curl -X GET "http://127.0.0.1:8000/v1/config/cookies" \
  -H "X-API-Key: your_service_key"
```

## 7. 常见命令

```bash
./scripts/rag.sh start
./scripts/rag.sh status
./scripts/rag.sh stop
./scripts/rag.sh restart
./scripts/rag.sh clear-db
./scripts/rag.sh wxocr-setup
./scripts/rag.sh wxocr-test
make up
make health
make mcp-run
```

## 8. 相关文件

- [MCP.md](/home/cr/codes/rag-backend/MCP.md)
- [docker-compose.yml](/home/cr/codes/rag-backend/docker-compose.yml)
- [Makefile](/home/cr/codes/rag-backend/Makefile)
- [scripts/check-health.sh](/home/cr/codes/rag-backend/scripts/check-health.sh)
- [scripts/setup-codex-mcp.sh](/home/cr/codes/rag-backend/scripts/setup-codex-mcp.sh)
