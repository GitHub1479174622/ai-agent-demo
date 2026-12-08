# 工程质量评分卡

> 更新基线：2026-12-08。分数反映代码与 CI 可验证证据，不代表生产就绪。

评分：0 缺失；1 文档/初步脚手架；2 有可执行代码与自动化验证用例；3 持续运行且有指标；4 成熟治理和回归机制。没有证据不打高分。

| 领域 | 当前分 | 目标 | 证据/差距 |
|---|---:|---:|---|
| Agent 上下文与指令 | 2 | 3 | 有入口、索引、认证/数据库/工具专题文档及执行计划；尚无实际 LangGraph workflow |
| 架构边界 | 2 | 3 | 有 auth、application facade、security、tools、PostgreSQL adapter；尚无完整 API / Agent app |
| 自动化测试 | 2 | 3 | GitHub Actions 34/34 测试通过，包括 JWT、租户、Gateway、SQLite/PostgreSQL RLS 与工具运行链 |
| CI 质量门禁 | 2 | 3 | Ruff、compileall、34 个测试、Harness contract、SQL policy eval 10/10、PostgreSQL 16 service integration 均通过；暂无长期趋势指标 |
| 数据与 SQL 安全 | 2 | 4 | 有 JWT/Scope、membership RLS、PostgreSQL read-only/RLS adapter；生产 IdP 与正式业务表策略仍需接入 |
| 可观测性与审计 | 1 | 3 | 有结构化事件和工具意图审计；无集中存储、指标、分布式追踪与告警 |
| Agent 评测 | 2 | 3 | 有合成 SQL 策略回归 10/10；无 LLM/业务结果端到端评测 |
| 发布与运维 | 0 | 3 | 无生产部署、密钥托管、回滚和事故响应运行手册 |

## 下一阶段

1. 配置生产 IdP/JWKS、密钥轮换、token 撤销/会话终止，并将 AuthenticatedAgentToolRuntime 接入真实 HTTP API。
2. 由 DBA 为正式业务表建立并验证 RLS、列权限、非超级用户只读账号、连接池和资源配额。
3. 将 AgentToolGateway 作为真实 Agent 工作流唯一工具出口；进行旁路审计。
4. 建立业务指标、Text2SQL、证据化回答和提示注入的合成/脱敏评测集。
5. 接入集中审计、指标、追踪、告警和生产运维流程。
