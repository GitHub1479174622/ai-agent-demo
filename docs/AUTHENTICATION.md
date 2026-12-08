# 认证、授权与租户上下文

## 请求信任链

当前框架无关请求入口由 AuthenticatedAgentToolRuntime 和 AuthenticatedContextResolver 组成：

HTTP Authorization: Bearer <JWT>
→ BearerTokenAuthenticator
→ VerifiedPrincipal(subject_ref)
→ requested tenant selector
→ PostgresTenantMembershipDirectory
→ TenantContext(subject_ref, tenant_ref, scopes)
→ AgentToolGateway
→ registered executor

AuthenticatedAgentToolRuntime.invoke() 将 context resolver 和 tool gateway 组合成唯一请求入口。API adapter 应调用它，而不是自己构造 TenantContext 或直接调用 executor。

JWT 验签不直接授予业务权限。客户端可以选择租户，但选择值只是查询条件；服务端 membership directory 必须独立确认该主体对该租户有有效成员关系，并返回其 Scope。

## 验证策略

- 只接受 RS256，不跟随 JWT header 中的 alg 选择算法。
- 使用固定 HTTPS JWKS endpoint 解析签名密钥。
- 强制校验 issuer、audience、exp、iat、sub。
- 令牌验证失败统一 fail closed，不把密钥查找、签名或 claim 细节返回给调用者。
- membership 每次请求重新查询，检查 active 和 valid_until，权限变更不依赖长生命周期缓存。

## 接入示例

应用启动时从安全配置注入 issuer、audience、JWKS URL 和数据库连接串：

- 使用 PyJwksSigningKeyResolver 加载 IdP 的 HTTPS JWKS。
- 使用 BearerTokenAuthenticator 验证签名与标准 claims。
- 使用 PostgresTenantMembershipDirectory 查询租户成员关系。
- 使用 AuthenticatedContextResolver.resolve(Authorization header, requested tenant) 生成 TenantContext。
- 将 AuthenticatedAgentToolRuntime 暴露给 API handler；handler 只传入 Authorization header、租户 selector、tool name 和 tool arguments。

请勿把密钥、令牌或连接串提交到仓库。不要从模型输出、请求 JSON 或自定义 role/scope header 创建 TenantContext。

## 成员关系数据库

执行 migrations/postgres/0001_tenant_memberships.sql 后，authz.tenant_memberships 保存主体、租户、Scope、启用状态和有效期。由可信身份/业务管理流程负责维护这些成员关系；普通 Agent 请求不能自行添加或提升 Scope。

data_agent_authz_reader 是 NOLOGIN、NOSUPERUSER、NOBYPASSRLS 的专用角色，只授予 membership 表 SELECT。表的 RLS policy 要求 subject_ref 等于事务本地 app.subject_ref。部署登录角色只允许 SET ROLE 到此专用角色。

权限服务故障必须 fail closed：membership 查询失败应返回服务错误，不得转成匿名身份、默认租户或空限制继续执行。

## 仍需真实 IdP 配置和评审

- 生产 IdP issuer、audience、JWKS endpoint 和 signing-key rotation。
- 令牌撤销/会话终止策略。当前为离线 JWT 验签；membership 每次查询会复核租户成员状态，但没有独立 token denylist/introspection。
- 用户离职、租户关闭、权限回收和审计审批流程。
- API 的 HTTP 401/403/503 映射、限流、Cookie 场景的 CSRF 保护及 request-id 处理。
- 多 IdP、多 audience、密钥轮换和故障切换的集成验证。

绝不可将客户端传入的 role、scope、subject 或租户字段当作认证事实。
