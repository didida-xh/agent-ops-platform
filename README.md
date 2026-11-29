# 生产级 Agent 服务

把 ReAct Agent 从"能跑通"推进到"能上线"：**评测门禁、trace 回放、高风险动作人工确认、失败兜底、灰度与一键回滚**。

基座是 LangGraph 版 ReAct（天气 / 计算 / 知识库检索 / 写文件四个工具），PostgreSQL 存事件与检查点，Docker Compose 起本地依赖。

## 能力

| 能力 | 实现 |
|---|---|
| 评测门禁 | 50 条三级难度数据集，规则判定 + 复合判定，`eval/gate.py` 低于阈值阻断 |
| trace 回放 | 每步写入 `events` 表（连续 `seq`、耗时、token、错误），一条命令还原链路 |
| 人工确认 | `write_file` 标记高风险，`interrupt()` 挂起，审批 CLI 恢复，`approvals` 表留审计 |
| 失败兜底 | 工具超时（天气 20s / 其余 12s）、瞬时错误重试 1 次、重复调用拦截 |
| 灰度回滚 | `session_id` 稳定哈希分流 v1/v2，配置改一行生效，`--rollback` 一键归零 |

## 目录

```text
app/
  config.py        # .env 加载与路径锚定
  db.py            # 连接、按序执行 sql/*.sql
  events.py        # 会话与事件写入（advisory lock 取 seq、独立事务、截断）
  tools.py         # 工具注册、高风险标记、超时配置
  llm.py           # 模型客户端
  graph.py         # ReAct 图、埋点、interrupt、checkpointer
  main.py          # 单问 / --demo / --session
  replay.py        # 事件回放
  approve.py       # 审批 CLI
  rollout.py       # 灰度配置与分流
eval/
  dataset.jsonl    # 50 条评测集
  runner.py        # 批量执行与汇总
  judge.py         # 判定器（纯函数）
  metrics.py       # 指标计算
  gate.py          # 发布门禁
  dashboard.py     # 静态看板生成
infra/             # docker-compose（PostgreSQL + Redis）
sql/               # 表结构迁移，按文件名顺序执行
docs/              # 验收报告、看板
scripts/check.sh   # 本地评测 + 门禁
```

## 快速开始

```bash
# 1. 依赖
docker compose -f infra/docker-compose.yml up -d

# 2. 配置
cp .env.example .env      # 填入 DEEPSEEK_API_KEY / DASHSCOPE_API_KEY

# 3. 跑一条
python -m app.main "帮我算 (23*4+10)/2" --session demo
python -m app.replay demo
```

依赖安装：`pip install -r requirements.txt`（Python 3.9）。

## 常用命令

| 命令 | 作用 |
|---|---|
| `python -m app.main "<问题>" --session <id>` | 单条对话 |
| `python -m app.main --demo` | 四条演示问题 |
| `python -m app.replay <id>` | 回放会话事件链 |
| `python -m app.approve --session <id> --approve` | 批准挂起的高风险动作 |
| `python -m app.approve --session <id> --reject --note "原因"` | 拒绝 |
| `python -m app.rollout --percent 20` | 设置 v2 流量 |
| `python -m app.rollout --rollback` | 回滚到全 v1 |
| `python -m eval.runner` | 跑全量评测并出报告 |
| `python -m eval.gate` | 门禁判定（读最新报告） |
| `python -m eval.dashboard` | 生成 `docs/dashboard.html` |
| `bash scripts/check.sh` | 评测 + 门禁一条龙 |

## 指标（最近一次全量）

| 指标 | 实测 |
|---|---|
| 通过率 | 50/50，100% |
| 平均工具轮次 | 1.24 |
| 参数错误率 | 1.61% |
| 失败恢复率 | 100%（4/4） |
| 死循环率 | 0 |

门禁只看 41 条稳定用例，排除依赖外部天气接口的 9 条，避免网络抖动造成误报。详见 [docs/验收报告.md](docs/验收报告.md)

## 设计要点

1. **events 与 checkpoints 分工**：前者是可读审计日志，用于回放与统计；后者是 LangGraph 状态快照，用于多轮记忆与 `interrupt` 恢复。二者不可互相替代。
2. **工具失败回喂而非上抛**：执行异常转成结构化错误塞进 `ToolMessage`，模型才有机会修正参数、改成连乘或放弃。
3. **高风险动作在编排层拦**：不靠提示词求模型自觉，`interrupt()` 挂起等人工决策，决策落 `approvals` 表。
4. **门禁口径与执行口径分离**：评测跑全部 50 条保留证据，门禁只对稳定子集卡阈值。

## 已知局限

- 困难题 10/10，暂无区分度；恢复率样本仅 4 条
- 天气依赖外部接口，偶发 20s 超时
- CI 为手动触发（未配置仓库 secrets），本地用 `scripts/check.sh` 替代
- 未做 Kubernetes、Grafana、Redis 幂等缓存
