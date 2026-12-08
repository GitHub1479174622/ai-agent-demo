# 工程质量评分卡

> 更新基线：2026-12-08。当前只记录代码与 CI 可验证证据，不代表生产就绪。

评分：0 缺失；1 文档/初步脚手架；2 有可执行代码与自动化验证用例；3 持续运行且有指标；4 成熟治理和回归机制。没有证据不打高分。

| 领域 | 当前分 | 目标 | 证据/差距 |
|---|---:|---:|---|
| Agent 上下文与指令 | 2 | 3 | 有入口、索引、专题安全文档及工具调用边界；尚无实际 LangGraph workflow |
| 架构边界 | 2 | 3 | 有分层约束、auth、security、tools、PostgreSQL adapter；尚无完整 API/Application app |
| 自动化测试 | 2 | 3 | 有 JWT、租户、工具 Gateway、SQLite/PostgreSQL RLS 测试；以最新 CI 结果为准 |
| CI 质量门禁 | 2 | 3 | lint、compile、unittest、Harness contract、SQL policy eval 和 PostgreSQL service integration |
| 数据与 SQL 安全 | 2 | 4 | 有 JWT/Scope 边界、membership RLS、PostgreSQL read-only/RLS adapter；生产 IdP 与业务表策略仍需接入 |
| 可观测性与审计 | 1 | 3 | 有结构化事件和工具调用意图审计；无集中存储、指标、分布式追踪与告警 |
| Agent 评测 | 2 | 3 | 有合成 SQL 策略回归；无 LLM/业务结果端到端评测 |
| 发布与运维 | 0 | 3 | 无生产部署、密钥托管、回滚和事故响应运行手册 |

## 下一阶段

1. 将 AuthenticatedContextResolver 接入真实 API 中间件，并配置生产 IdP/JWKS 和 token revocation。
2. 由 DBA 为正式业务表建立并验证 RLS、列权限、只读账号与资源配额。
3. 将 AgentToolGateway 设为唯一模型工具出口，接入真实应用工作流。
4. 建立业务指标、Text2SQL、证据化回答和提示注入的合成/脱敏评测集。
5. 接入集中审计、指标、追踪、告警和生产运维流程。
