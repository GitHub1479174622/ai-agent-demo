# 项目架构

> 当前具备可测试的认证适配、租户目录、AuthenticatedAgentToolRuntime、工具 Gateway 和 PostgreSQL RLS 执行适配器；尚未接入真实 IdP、HTTP API 或生产数据。

## 核心请求链

HTTP Bearer token → JWT signature/issuer/audience/time verification → verified subject → server-side tenant membership and Scope lookup → TenantContext → AuthenticatedAgentToolRuntime → AgentToolGateway → authorized executor → SQL AST policy → read-only database transaction + RLS → evidence-backed response.

## 分层与依赖方向

| 层 | 职责 | 当前模块/约束 |
|---|---|---|
| API / Presentation | HTTP 接口、认证上下文传递 | 尚未实现具体 FastAPI app；应调用 application/tool_runtime.py |
| Application | 认证请求与工具调用编排 | AuthenticatedAgentToolRuntime 提供框架无关入口；LangGraph workflow 未实现 |
| Domain | 业务概念、指标定义、领域规则 | 尚未实现 |
| Infrastructure | 数据库、模型、缓存适配器 | SQLite 与 PostgreSQL 只读执行适配器；尚无生产 DB 配置 |
| Auth / Security | JWT、成员目录、Scope、SQL 策略 | auth/tokens.py、auth/authorization.py、security/sql_policy.py |
| Tools | 工具注册与执行授权 | tools/policy.py、tools/gateway.py |
| Evaluation / Observability | 合成评测、审计、日志 | 有 SQL 策略评测和结构化审计；无集中指标/追踪后端 |

依赖方向：Presentation → Application → Domain；Infrastructure 实现内层定义的端口/协议。Auth/Security 作为应用调用的边界，不依赖 Web 框架或 LLM SDK。

## 已实现的安全边界

- JWT 使用固定 RS256、HTTPS JWKS、issuer/audience/exp/iat/sub 校验。
- Verified subject 必须再通过 PostgreSQL tenant membership directory 查询 Scope，租户选择本身不是授权。
- membership 表通过 subject-scoped RLS 限制 authz reader 只读取当前主体的成员记录。
- AuthenticatedAgentToolRuntime 串联身份认证、tenant membership 和 AgentToolGateway。
- AgentToolGateway 将 ToolPolicy 和固定 executor registry 绑定，先鉴权、审计意图，再调用已注册 executor。
- PostgreSQL 执行器每次使用事务级只读、SET ROLE、search_path、tenant GUC、statement/lock timeout、参数绑定和行数限制。
- PostgreSQL RLS 与 AST 注入双重约束；SQLite 仍保留为轻量参考实现。
- 审计只记录结构化元数据，不记录 SQL、Prompt、参数或结果明文。

这些能力必须由具体 API/Application 装配接入；模块存在不等于所有真实请求已经经过边界。

## 关键架构不变量

- 所有身份来自已验证的签名 token；Scope 和 tenant membership 由服务端目录决定。
- 请求上下文不可由 Agent、请求 JSON 或模型工具参数覆盖。
- 只能向 Agent 暴露 AgentToolGateway；禁止工具旁路。
- 所有 SQL 经目标方言的 AST allowlist 和驱动参数绑定。
- PostgreSQL 业务账号不是 owner/superuser/BYPASSRLS；RLS policy 强制租户边界。
- 每条数据查询使用只读事务、租户上下文、超时和行数预算。
- 可观测性只记录脱敏元数据；策略通过不能替代业务指标与结果证据。

## 生产上线前提

真实 IdP 配置、业务表 RLS/GRANT、非 superuser 登录角色、secret management、目标 PostgreSQL 的专项安全验证、API wiring、告警与数据治理审批均尚未完成。禁止直接接入真实银行客户数据。
