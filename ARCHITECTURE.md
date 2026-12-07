# 项目架构

> 当前架构包含可运行的安全基础模块，但尚无业务 Agent、认证服务或生产数据连接。

## 产品上下文

趣米 Data Agent 面向银行、营销管理人员和政府项目负责人，提供自然语言数据查询、分析、可视化和决策辅助。核心链路：问题理解 → 指标/范围识别 → 可信身份/权限上下文 → SQL 候选生成 → AST 策略校验与租户约束 → 只读执行 → 结果分析 → 证据化回答。

## 分层与依赖方向

| 层 | 职责 | 当前模块/约束 |
|---|---|---|
| API / Presentation | HTTP 接口、请求响应模型、认证上下文传递 | 尚未实现；不可直接拼 SQL |
| Application | 用例编排、Agent 工作流、事务边界 | 尚未实现；先授权再执行工具 |
| Domain | 业务概念、指标定义、领域规则 | 尚未实现；不依赖基础设施 |
| Infrastructure | LLM、数据库、缓存、向量库适配器 | 当前有 SQLite 只读参考执行器；未接生产 DB/LLM |
| Security | 身份上下文、SQL AST 策略、工具权限门 | \`security/identity.py\`、\`security/sql_policy.py\`、\`tools/policy.py\` |
| Evaluation / Observability | 合成评测、审计、日志/指标/追踪 | 有 SQL 策略评测和 JSON 审计事件；无指标/追踪后端 |

依赖方向：Presentation → Application → Domain；Infrastructure 实现内层定义的端口/协议。Security 可作为 Application 调用的策略边界，但不得依赖 Web 框架或 LLM SDK。

## 已实现的安全边界

- SQLGlot AST 校验仅允许受限单条 SELECT、配置表列白名单和安全函数，并拒绝不支持的语法。
- SQL 策略为每个查询表注入基于可信 \`TenantContext\` 的租户谓词，强制 LIMIT 上限和命名参数。
- SQLite 执行器额外设置只读打开模式（文件型入口）、\`query_only\`、authorizer、执行超时和返回行数上限。
- 工具策略验证工具注册、Scope、参数 schema 和可信上下文字段覆盖。
- 审计只记录结构化元数据，不记录 SQL、Prompt、参数值或结果行。

这些能力必须通过应用层编排接入；仅仅存在模块不等于所有请求已经经过这些边界。

## 目标目录

\`\`\`text
src/data_agent/{api,application,domain,infrastructure,security,tools,observability,evaluation}/
tests/{unit,integration,security,evaluation}/
docs/{design-docs,exec-plans}/
\`\`\`

不要为匹配目录而创建空模块；每个模块都必须有清晰职责和测试。

## 关键架构不变量

- 所有外部输入和模型输出在边界处校验；模型输出永远不可信。
- 身份/租户上下文必须由可信认证层提供，不能由 Agent 或用户参数决定。
- 模型提出计划，可信代码决定授权、SQL 策略和执行限制。
- 所有数据访问绑定主体、租户、数据范围、用途和审计上下文。
- 默认只读；强制超时、行数上限和资源配额。
- 可观测性只记录脱敏元数据，不记录密钥、客户原始数据或敏感参数。
- 策略通过不能替代业务指标验证、结果证据和人工复核。

## 变更规则

跨层依赖、权限边界或查询执行策略变化，必须更新设计文档并附自动化测试。生产 DB 方言、连接池或 RLS 变更必须增加真实目标数据库的安全集成测试。禁止只用注释或 Prompt 约束架构。
