# Agent 工具执行边界

## 唯一应用调用入口

AuthenticatedAgentToolRuntime 将 AuthenticatedContextResolver 和 AgentToolGateway 组合成单一调用面。HTTP handler 不应自行创建 TenantContext，也不应直接调用 executor。

请求顺序：

API request
→ AuthenticatedAgentToolRuntime.invoke
→ JWT verification
→ Tenant membership / Scope lookup
→ TenantContext
→ AgentToolGateway.execute
→ ToolPolicy: registry / scope / required args / types / identity-field denylist
→ immutable AuthorizedToolCall
→ audit intent（审计失败阻止工具执行）
→ registered executor
→ audit outcome

## 必须使用统一 Gateway

AgentToolGateway 将 ToolPolicy 与固定 executor registry 绑定。初始化时两侧名称必须完全一致；Agent runtime 只能拿到 gateway.execute() 接口，不能拿到底层 executor、数据库连接或凭据。

## 使用约束

- Tool definitions 和 executor registry 必须由应用启动时静态装配，不允许模型动态注册工具。
- 每个 tool 定义最小 Scope、明确参数 schema 和参数类型；拒绝未知参数。
- subject、tenant、role、scope 等可信上下文从 TenantContext 传入 executor，禁止从模型参数覆盖。
- 授权参数会被深度快照并冻结；循环对象、过深/过大的对象、未知值类型均拒绝。
- Gateway 审计不记录原始参数、Prompt、结果值或凭据，只记录动作、内部主体/租户引用、策略版本、耗时和状态。
- 工具意图审计写入失败时，工具不会执行。
- 仅 gateway 作为 Agent tool surface；禁止将 psycopg connection、连接池、HTTP session 或任意 Python callable 暴露给模型。
- 工具返回值仍是不可信内容；必须经过 schema/长度/数据分类和输出脱敏后才能进入后续提示词或 API 响应。

## 当前限制

当前提供的是认证到工具执行的应用 facade，不是完整 LangGraph/FastAPI Agent workflow；业务工具仍由项目接入方实现。Gateway 的存在不代表所有调用已接入，必须在最终应用入口检查依赖装配，并用集成测试验证没有旁路。
