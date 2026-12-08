# 工程知识库索引

本目录是工程知识的事实来源。按任务选择文档，不要把所有内容一次性注入 Agent 上下文。

| 文档 | 适用场景 |
|---|---|
| [产品上下文](PRODUCT.md) | 产品目标、用户旅程、非目标 |
| [安全基线](SECURITY.md) | 身份、数据安全、SQL、租户、模型调用、审计 |
| [认证与租户目录](AUTHENTICATION.md) | JWT/JWKS、成员关系、Scope、可信 TenantContext |
| [PostgreSQL 与 RLS](POSTGRESQL.md) | 只读角色、事务上下文、RLS、业务表 grants |
| [Agent 工具执行边界](AGENT_TOOL_RUNTIME.md) | Tool Gateway、注册表、审计和旁路控制 |
| [可观测性与审计](OBSERVABILITY.md) | 结构化审计、日志、追踪、指标和隐私 |
| [Agent 与 SQL 评测](EVALUATION.md) | 合成评测集、回归命令和评测边界 |
| [质量评分](QUALITY_SCORE.md) | 当前状态、差距和改进目标 |
| [计划约定](PLANS.md) | 复杂任务计划和完成标准 |
| [核心工程原则](design-docs/core-beliefs.md) | Agent 工作原则 |
| [设计文档索引](design-docs/README.md) | 架构决策和设计提案 |
| [执行计划](exec-plans/README.md) | 活跃/完成计划及技术债 |

## 维护规则

- 文档必须指向真实代码/测试，或明确标注为目标/提案。
- 重要约束尽可能配套自动化检查；文档不能替代运行时安全控制。
- 架构、安全行为变化时同步更新文档和测试。
- 定期清理过时内容，避免多个冲突的事实来源。
