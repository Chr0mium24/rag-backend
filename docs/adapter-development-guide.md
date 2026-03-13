# Adapter 开发流程与准则

## 目标
本规范用于约束 `adapters/` 下的开发方式，保证 OCR / B站 / 小红书 / 微信 adapter 的行为一致、可维护、可扩展。

## 核心准则
1. 先复用共享层，再写业务层。
2. adapter 内不允许重复造请求封装。
3. adapter 领域错误不允许直接抛裸 `RuntimeError` / `ValueError`。
4. 对外接口保持稳定、显式。
5. 结构化返回优先补 `TypedDict`。
6. adapter 只做 provider 能力，不做跨类型总路由。

## 路由分层（新增）
- adapter 层只做“单 provider 内部解析”。
- 输入解析顺序建议：先 URL，再 provider 的短标识（如 B 站 BV）。
- 跨 provider 的分流（bili/xhs/wechat/base64 文件等）必须放在 `app/router.py`，不要放在 `adapters/*`。
- 约束：adapter 禁止出现总路由函数（如 `route`/`dispatch`/`ocr_text` 这类聚合入口）。

## 必须复用的共享组件
- `adapters/common/http.py`
  - `request_with_retry`
  - `request_json`
  - `request_text`
- `adapters/common/errors.py`
  - `AdapterInputError`
  - `AdapterConfigError`
  - `AdapterRequestError`
  - `AdapterResponseError`
- `adapters/common/env.py`
  - `get_env`
  - `require_env`
- `adapters/common/config.py`
  - `get_adapter_config`
  - `load_adapter_config`
- `adapters/common/vendor.py`
  - `ensure_vendor_on_path`

如果共享层能力不够，先补共享层，再给 adapter 使用。

## 错误模型（统一）
- 输入问题：`AdapterInputError`
- 配置/环境问题：`AdapterConfigError`
- 网络/HTTP问题：`AdapterRequestError`
- 上游业务响应问题：`AdapterResponseError`

错误对象必须带：
- `provider`：如 `bili` / `xhs` / `ocr` / `wechat`
- `operation`：稳定的操作名
- `details`：最小必要上下文（如 `url`、`status_code`、关键参数）

## 请求层（统一）
所有 HTTP 请求统一经过 `adapters/common/http.py`。  
通用参数通过环境变量集中控制：
- `ADAPTER_HTTP_TIMEOUT`
- `ADAPTER_HTTP_RETRIES`
- `ADAPTER_USER_AGENT`

禁止在各 adapter 内各自实现超时、重试、UA。

## 配置分层（必须）
- `.env` 只放凭据（API key、secret、cookie、token）。
- 非敏感运行配置（例如第三方 `base_url`）放 `config/adapters.json`。
- 任务级策略放任务配置（例如 `task/config.json`），不要和密钥混放。
- 示例：
  - `JINA_API_KEY` 在 `.env`
  - `jina.base_url` 在 `config/adapters.json`
  - `wechat.format` 在 `task/config.json`

## 返回类型策略
建议：
1. 保留每个 adapter 的自然返回形态（不要强行统一成同一大字典）。
2. 结构化字典返回补 `TypedDict`。
3. 简单文本结果继续返回 `str`。
4. 如果需要统一返回结构，建议提供 `*_payload` 方法并保持形态一致。

当前类型示例：
- `adapters.bili.subtitle.BiliSubtitleResult`
- `adapters.xhs.article.XHSNoteInfo`
- `adapters.wechat.article.WechatArticleJson`
- `adapters.bili.subtitle.BiliVideoPayload`
- `adapters.xhs.article.XHSNotePayload`
- `adapters.wechat.article.WechatArticlePayload`

统一 payload 建议字段：
- `provider`
- `input`
- `route`
- `warnings`
- `data`

微信公众号建议默认使用 `fmt="auto"`：优先 `html`，遇到壳页面自动回退 `json`。

## Vendor 依赖准则
当 adapter 依赖 `vendors/*` 子模块时：
1. 禁止运行时全局 `os.chdir`。
2. 禁止直接改 vendor 源码文件。
3. 相对路径脆弱时，在 adapter 运行时层做动态加载/绝对路径修复。
4. 提前校验依赖（如 xhs 的 `node_modules`）。

## 新增 Adapter 标准流程
1. 在 `adapters/<provider>/` 新建模块。
2. 写公共函数签名和类型提示。
3. 为结构化返回补 `TypedDict`。
4. 接入 `common/http.py` 和 `common/errors.py`。
5. 在以下位置增加懒加载导出映射：
   - `adapters/<provider>/__init__.py`
   - `adapters/__init__.py`
6. 如有新配置项，更新 `.env.example`。
7. 进行编译检查和最小回归。

## 校验命令
```bash
python3 -m py_compile adapters/common/*.py adapters/*/*.py mytest/task/run_urls.py
uv run python scripts/lint_adapter_rules.py
uv run python mytest/task/run_urls.py
```

## Linter 强制（推荐）
项目已提供自定义规则检查脚本：`scripts/lint_adapter_rules.py`。  
检查项：
- 禁止 provider adapter 直接使用 `requests.*`
- 禁止 provider adapter 抛 `RuntimeError` / `ValueError`
- 禁止在 provider adapter 定义总路由函数（`route` / `router` / `dispatch` / `ocr_text`）

建议在 CI 中加入：
```bash
python3 -m py_compile adapters/common/*.py adapters/*/*.py
uv run python scripts/lint_adapter_rules.py
```

## 代码评审拒绝条件
满足任一条应拒绝合并：
- 新增 `requests.*` 调用绕过 `common/http.py`
- 新增裸 `RuntimeError` / `ValueError` 处理 adapter 领域错误
- 新增对外结构化返回但未补 `TypedDict`
- 新增 vendor 逻辑依赖全局 `cwd`
- 新增 adapter 总路由函数（跨 provider 分流）
