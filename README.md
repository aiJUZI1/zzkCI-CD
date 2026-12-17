# ci-retry-monitor

一个轻量的 CI 失败监控与自动重试工具：接收流水线失败 Webhook，对失败日志做分类，只对“环境/基础设施类”失败做带指数退避的重试，对凭证、脚本、测试、磁盘等确定性失败直接跳过，避免无效重跑。

> 项目定位：用 Python 在 CI/CD 场景里做一个可运行、可测试、可演示的小型服务，重点在流水线失败归因与重试策略，而不是重造 Jenkins。

## 功能

- 接收 `POST /webhook/ci-failed`，返回 `202` 和判定后的记录。
- 规则分类器：`401/403`、许可证、凭证 → `credential`；超时、`502/503/504`、runner 离线 → `infra`；磁盘满、测试断言失败 → 不重试。
- 未知日志默认**不重试**（安全优先）。
- 重试策略：指数退避（默认 30s 起，×2，上限 3600s）+ 20% 抖动，默认最多 3 次。
- `event_id` 幂等：同一事件重复投递不会重复入队、不增加 attempts。
- SQLite 持久化运行记录，FastAPI 提供查询与手动 tick 接口。
- 测试：分类器、退避、存储、服务状态机、HTTP 接口（真实 TestClient）。
- CI：GitHub Actions 跑 ruff + pytest；提供 Dockerfile。

## 架构

```
CI 平台 (Webhook)
      │  POST /webhook/ci-failed {event_id, pipeline_id, build_id, log}
      ▼
classify(log) ──不可重试──▶ SKIPPED（记录原因，不再处理）
      │ 可重试
      ▼
SCHEDULED(next_retry_at = now + backoff)
      │  定时 / internal/tick 到期
      ▼
provider.retry(pipeline_id, build_id)  （真实平台适配点，当前 MockProvider）
      ├─ 成功 → RETRIED
      └─ 失败 → attempts < max ? 重新 SCHEDULED : EXHAUSTED
```

数据模型：`event_id / pipeline_id / build_id / log / verdict / category / attempts / status / next_retry_at / created_at / updated_at`。

## 快速开始

需要 Python 3.10+。

```bash
cd ci-retry-monitor
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install fastapi uvicorn pytest httpx

# 启动服务（factory 模式，无模块级副作用）
uvicorn app.main:create_app --factory --port 8000
```

另开一个终端发一条失败事件（或直接运行 `python scripts/send_demo.py`）：

```bash
curl -X POST http://127.0.0.1:8000/webhook/ci-failed \
  -H "Content-Type: application/json" \
  -d '{"event_id":"e1","pipeline_id":"p1","build_id":"b42","log":"runner lost connection: timeout"}'
```

再手动触发一次到期处理：

```bash
curl -X POST http://127.0.0.1:8000/internal/tick
curl http://127.0.0.1:8000/api/runs/e1
```

演示注意：默认退避 30s，所以发完 Webhook 后要等 30s 左右再 tick 才会重试；想立即演示可把环境变量 `CI_BASE_DELAY` 设为 0。

### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `CI_RETRY_DB` | `ci_retry.db` | SQLite 路径 |
| `CI_MAX_RETRIES` | `3` | 最大重试次数 |
| `CI_BASE_DELAY` | `30` | 首次退避秒数 |
| `CI_FACTOR` | `2` | 退避倍数 |
| `CI_MAX_DELAY` | `3600` | 最大退避秒数 |
| `CI_JITTER` | `0.2` | 抖动比例 |

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/webhook/ci-failed` | 接收失败事件，202；重复事件返回已有记录，不重复处理 |
| GET | `/health` | 存活检查 |
| GET | `/api/runs?limit=100` | 最近的运行记录 |
| GET | `/api/runs/{event_id}` | 单条记录，不存在返回 404 |
| POST | `/internal/tick` | 处理当前到期的重试 |

## 分类规则

| 正则（忽略大小写，按顺序匹配） | 判定 | 类别 |
|---|---|---|
| `401/403/unauthorized/token.*(expired|invalid)/凭证/密码错误/许可证/license` | non_retryable | credential |
| `timeout/timed out/connection reset/502/503/504/runner.*(lost|offline)/构建机.*(离线|异常)` | retryable | infra |
| `disk full/no space left/磁盘.*满` | non_retryable | storage |
| `\bassertion\b/\btest\b.*\bfailed\b/测试.*失败` | non_retryable | test |
| 其他 | non_retryable | unknown |

## 设计决策（面试可讲）

- **默认不可重试**：漏判一个可重试只会少重试一次，误判一个不可重试会重复烧构建机、掩盖真实故障；保守策略更安全。
- **幂等**：Webhook 可能重复投递，用 `event_id` 主键 + `INSERT OR IGNORE`；重复事件不推进状态机。
- **退避 + 抖动**：避免大量失败同时重试冲击构建机；`next_retry_at` 持久化，服务重启不丢计划。
- **Provider 抽象**：`CIProvider.retry(pipeline_id, build_id)` 是接真实平台（蓝盾/Jenkins/GitLab CI）的唯一适配点，当前用 `MockProvider` 演示和测试。
- **可测试**：`clock` 注入 FakeClock，`rng` 注入随机种子，状态机、时间边界和 API 都能确定性测试，不需要真的 sleep。
- **不在日志 Webhook 里同步调重试接口**：先落库再异步处理，避免 Webhook 超时和重试耦合。

## 限制与下一步

- 目前分类是关键词规则，容易误判；下一步可接大模型做语义分类（这正是“AI+DevOps”发力点），规则作为兜底。
- 目前没有后台 Worker 进程（`app/worker.py` 提供循环入口，演示用 `/internal/tick` 代替）；真实部署可加 APScheduler 或独立 Worker + 锁。
- 真实平台适配器尚未实现；日志存储目前直接放 SQLite，生产应只存摘要/索引，完整日志留平台。
- 没有鉴权、限流和告警通知（飞书/企业微信机器人）。

## 测试

```bash
pytest --cov=app --cov-report=term-missing
ruff check app tests
```

测试无需外部服务：`tests/conftest.py` 提供 `:memory:` 的 SQLite、`FakeClock` 与 `MockProvider`。

## 目录

```
app/
  models.py       Run / FailureEvent / 枚举
  classifier.py   失败日志规则分类
  policy.py       退避策略（指数 + 抖动 + 上限）
  store.py        SQLite 持久化与到期查询
  provider.py     CIProvider 协议 + MockProvider
  service.py      状态机：handle_failure / process_due
  main.py         FastAPI 工厂 create_app + 路由
  worker.py       轮询入口
tests/            分类/退避/存储/服务/API 测试
scripts/send_demo.py  演示发 Webhook
.github/workflows/ci.yml   GitHub Actions
Dockerfile
```

源码体积约 20KB，压缩包（排除 `.venv`/缓存）不到 1MB，远低于 50MB。
