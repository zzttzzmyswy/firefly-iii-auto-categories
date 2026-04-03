# Firefly III 自动分类服务

连接自托管 [Firefly III](https://www.firefly-iii.org/)，在新建交易后根据**描述/备注**等文字信息，调用 OpenAI 自动选择分类并写回（**不读取附件图片**）。

## 功能

- 启动时拉取并缓存全部分类（`GET /api/v1/categories`）。
- **仅 Webhook**：新交易只通过 Firefly 推送触发处理（`Signature: t=...,v1=...`，HMAC-SHA3-256），从 `content.id` 读取交易组 ID；**不轮询** Firefly API。
- **幂等**：SQLite 记录已处理的交易组 ID，重复触发不会重复调用模型（除非你先清空库）。
- 更新交易时设置 `apply_rules=false`、`fire_webhooks=false`，降低与 Webhook 的循环风险。

## 环境变量

复制 [.env.example](.env.example) 为 `.env` 并按说明填写。

必填：`FIREFLY_BASE_URL`、`FIREFLY_TOKEN`、`OPENAI_API_KEY`、`WEBHOOK_SECRET`。

## Firefly 侧配置

1. 创建 **Personal Access Token**（Profile → OAuth）。
2. 在 **设置** 中启用 **Webhooks**，新建 Webhook：
   - URL：`https://<你的服务主机>:<端口><WEBHOOK_PATH>`（例如 `https://example.com:8765/webhook/firefly`）。
   - 触发：建议先只选 **交易创建**（避免「更新」与本服务写回形成循环）。
   - 响应内容：选择包含 **交易详情**（使 POST 体里带有 `content`，且含 `id` 字段）。
   - 将生成的 **secret** 填入本服务的 `WEBHOOK_SECRET`。
3. 确保运行本服务的环境能访问 `FIREFLY_BASE_URL` 的 HTTPS API。

## 运行

```bash
cd firefly-iii-auto-categories
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)   # 或手动 export
PYTHONPATH=. uvicorn src.main:app --host "$HOST" --port "$PORT"
```

- 健康检查：`GET /health`
- 手动刷新分类缓存：`POST /admin/refresh-categories`（生产环境建议加反向代理鉴权）

## 说明

- 分类对应 Firefly 的 **Categories**；若你希望用标签或预算，需要自行扩展代码。
- 若 `SKIP_IF_CATEGORY_SET=true`（默认），已带分类的交易会被跳过并记入已处理；需要重跑时请删除 `SQLITE_PATH` 中对应记录或调整逻辑。
- OpenAI 调用会产生费用；保持 `SKIP_IF_CATEGORY_SET=true` 可减少不必要调用。
- Webhook 投递失败时 Firefly 会按自身策略重试；本服务不提供 API 轮询补单。
