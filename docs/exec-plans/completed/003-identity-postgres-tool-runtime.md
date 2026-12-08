# 003 — 第三阶段：身份、租户、PostgreSQL 与工具执行链

状态：Completed（GitHub Actions 最新验证通过）  
日期：2026-12-08

## 目标

将第二阶段独立的安全组件编排成可复用的请求执行路径：可信 Bearer 身份、租户成员/Scope 授权、统一工具执行门和带数据库 RLS 的只读查询。

## 范围与交付

- RS256 Bearer JWT 验证：固定算法、HTTPS JWKS、issuer/audience/exp/iat/sub 校验。
- AuthenticatedContextResolver：租户 selector 不视为授权；经 PostgreSQL membership directory 确认当前主体成员关系与 Scope 后才构造 TenantContext。
- PostgreSQL membership migration：专用 NOLOGIN、NOBYPASSRLS reader role；membership 表开启 FORCE RLS，并通过 transaction-local subject context 限制读取范围。
- PostgresReadOnlyExecutor：连接池、SELECT-only AST policy、READ ONLY transaction、SET ROLE、transaction-local tenant GUC、search_path、statement/lock timeout、参数绑定、行数限制和脱敏审计。
- AgentToolGateway：固定 ToolPolicy/executor registry、Scope 和参数检查、深度快照冻结、审计意图先于执行；意图审计不可用时阻止调用。
- AuthenticatedAgentToolRuntime：组合认证/租户授权与 gateway，提供 API/Application 层可调用的统一 facade。
- PostgreSQL 16 CI service；集成测试直接执行真实 migration，并验证 subject RLS、租户 RLS、只读角色和 membership directory。
- 认证、PostgreSQL、Agent tool runtime 专题文档及更新的架构/安全/技术债记录。

## 验收

- [x] Bearer token signature、issuer、audience、time claims 拒绝路径有自动化测试。
- [x] 未授权租户在调用工具之前被拒绝。
- [x] membership RLS 只返回当前 subject 的记录。
- [x] PostgreSQL 只读角色拒绝写操作。
- [x] PostgresReadOnlyExecutor 在数据库 RLS 下只返回当前租户数据。
- [x] Agent tool 未注册、Scope 不足、参数覆盖、意图审计失败均拒绝。
- [x] 授权参数嵌套对象完成防篡改快照。
- [x] GitHub Actions PR run #177：Ruff 通过、compileall 通过、34/34 测试通过、Harness contract 通过、SQL policy eval 10/10（score=1.0）。

## 验证明细

CI 环境：Python 3.12、PostgreSQL 16、SQLGlot、PyJWT、psycopg 3。

PostgreSQL 集成测试实际执行 migration 和测试数据，覆盖：
- membership RLS 的 subject 隔离；
- membership directory 按 subject + tenant 查询 Scope；
- PostgreSQL AST + tenant predicate + RLS 双重过滤；
- 不依赖 AST 重写时，数据库 RLS 仍能单独过滤租户；
- 受限 reader role 不能写入。

## 安全边界与未完成事项

- 生产 IdP issuer/audience/JWKS、密钥轮换、token revocation/session termination 尚未配置；没有具体 FastAPI HTTP middleware。
- 生产业务表的 GRANT、FORCE RLS policy、非 superuser/非 owner/非 BYPASSRLS login role 必须由 DBA 按真实 schema 逐表配置和评审。
- CI 使用 postgres 管理身份建表和 SET ROLE 测试；该 DSN 不能作为生产运行凭据。
- AuthenticatedAgentToolRuntime / AgentToolGateway 尚未接入完整 LangGraph workflow；上线前必须审计所有 Agent 工具路径，确保无旁路。
- 尚无集中审计存储、指标、分布式追踪、告警和生产运行手册。
- 未完成 P0 安全审查前，不得接入真实银行客户数据。
