# Spider

统一处理 B 站 / 小红书 / 微信 / OCR 的后端服务，提供 provider 专用 API；内置前端页面仅用于调试。

## 1. 环境准备

要求：
- Python `>=3.11`
- `uv` 已安装

安装依赖：

```bash
uv sync
```

## 2. 配置

1. 复制示例配置：

```bash
cp .env.example .env
```

2. 编辑 `.env`（至少配置以下项）：
- `APP_API_KEYS`：服务鉴权 key（可多个，逗号分隔）
- `BAIDU_OCR_API_KEY` / `BAIDU_OCR_SECRET_KEY`
- `XHS_COOKIES`
- `BILI_COOKIE`
- `JINA_API_KEY`（如需 Jina）

3. 非敏感 provider 配置在：
- `config/adapters.json`（如 `wechat.base_url`, `jina.base_url`）

## 3. 启动服务

```bash
uv run uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload
```

启动后：
- API 文档：`http://127.0.0.1:8000/docs`
- 前端页面：`http://127.0.0.1:8000/ui`
- 健康检查：`http://127.0.0.1:8000/healthz`

### 前端说明（调试用）

- 前端源码目录：`frontend/`
- 入口页面：`frontend/index.html`
- 交互入口：`frontend/js/main.js`
- 主要模块：`frontend/js/api.js`、`frontend/js/render.js`、`frontend/js/dom.js`
- 不需要单独启动前端 dev server，跟随 FastAPI 一起由后端静态挂载（`/ui`）。
- 前端调用的是 debug 路由：`/debug/v1/process_*`。

常见前端改动流程：
1. 启动后端（上面的 `uvicorn` 命令）。
2. 修改 `frontend/index.html` 或 `frontend/js/*.js`。
3. 浏览器刷新 `http://127.0.0.1:8000/ui` 查看效果（必要时强刷）。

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
```

单条抓取（XHS 笔记）：

```bash
curl -X POST "http://127.0.0.1:8000/v1/xhs/note" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_service_key" \
  -d '{"note_url":"https://www.xiaohongshu.com/explore/<note_id>?xsec_token=<token>&xsec_source=pc_user"}'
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
