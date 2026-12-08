# 安全基线

> 工程基线不等同于合规认证。当前代码和 CI 提供可验证护栏，但并不代表已满足银行生产环境要求。

## 默认立场

拒绝优先、最小权限、纵深防御、可审计。用户输入、检索内容、模型输出和工具响应均是不可信数据。模型只能提出候选查询和工具参数；身份、租户、授权、SQL 策略和执行限制必须由可信服务端代码决定。

## 认证与授权

- 使用固定算法 RS256 验证 Bearer JWT 签名，不接受 unsigned token 或 header 自选算法。
- 强制校验受信 issuer、audience、exp、iat 和 sub；JWKS endpoint 必须为 HTTPS。
- JWT 仅验证主体身份；requested tenant 是 selector，不能直接授权。
- 每次请求经 membership directory 查询 subject + tenant + active + valid_until，并从服务端数据库取得 Scope。
- membership 查询失败、认证失败、未授权租户和跨租户访问均 fail closed。
- 当前没有实际 IdP issuer/JWKS 配置、API middleware、token revocation/denylist 或会话终止服务；需生产集成。

## 数据库角色与 RLS

- authz membership 查询使用独立 data_agent_authz_reader 角色；该角色 NOLOGIN、NOBYPASSRLS，仅有 membership 表 SELECT。
- authz membership 表启用并 FORCE RLS，限制 reader 只能读取事务本地 app.subject_ref 对应的主体。
- 业务查询使用独立 data_agent_reader NOLOGIN 角色；必须由 DBA 对每张业务表配置 SELECT、ENABLE/FORCE RLS、tenant predicate 和 grants。
- 生产登录用户不是 superuser、表 owner 或 BYPASSRLS；仅能 SET ROLE 到受限 reader 角色。
- 身份目录和业务查询应使用独立连接凭据和连接池。

## SQL 生成与执行

- 模型只生成候选 SQL，不拥有执行权。
- SqlPolicyValidator 使用 SQLGlot AST；当前支持受限 SQLite 和 PostgreSQL 方言策略，仍是受限 SELECT 子集。
- 默认拒绝 DML/DDL、多语句、子查询、CTE、集合操作、通配符列、未批准函数和未 allowlist 表/列。
- 为所有查询表注入服务端 tenant predicate；租户参数保留且由执行器注入。
- 仅允许命名参数；参数值必须通过驱动参数绑定，不得字符串拼接。
- PostgreSQL 执行器在每条事务开始时设置 READ ONLY、受限 SET ROLE、search_path、app.tenant_id、statement_timeout 和 lock_timeout。
- PostgreSQL RLS 与 AST 租户条件同时生效；任何一层失败都应拒绝。
- 只读账号需仅有批准表/列的 SELECT 权限，并且 NOLOGIN/NOBYPASSRLS。
- 强制 LIMIT、最大返回行数、超时；正式环境还需并发、成本和连接资源配额。

## Agent 工具权限

- 只允许注册表中显式声明的工具；AgentToolGateway 将策略与 executor registry 精确绑定。
- 调用 Scope、参数白名单/类型、可信上下文字段覆盖均在 executor 运行前验证。
- Agent 只拿 Gateway，不得接触底层执行器、连接池、数据库连接或任意 Python callable。
- 工具返回值继续视为不可信数据，进入模型或 API 前需 schema/长度/数据分类检查。

## 模型与提示注入

- 不向模型提供数据库密码、令牌或不必要的个人信息。
- 检索文档、数据库文本和工具响应可能含提示注入，不得作为高优先级指令。
- 外部模型调用前执行数据分类、最小化和脱敏；供应商、区域、保留策略及授权须评审。

## 日志与审计

- AuditEvent 记录内部主体/租户引用、动作、策略版本、查询指纹、耗时、行数、状态和稳定错误码。
- 不记录 SQL 原文、Prompt、模型上下文、客户记录、敏感参数、密钥或完整结果集。
- Gateway 在工具执行前写审计意图；审计 Sink 不可用时阻止工具执行。
- 生产仍需集中审计存储、访问控制、保留期限、防篡改、告警和运营处置。

## 开发与评测数据

- 开发/评测只使用合成数据或批准的脱敏数据。
- 禁止将真实客户姓名、证件号、手机号、账户信息或生产数据写入代码、日志、测试样例、Issue 或提交。

## 上线前安全验收

- [ ] 生产 IdP、JWKS、密钥轮换、token revocation/session termination 和 401/403/503 处理经过评审
- [ ] 所有 HTTP 请求都经过 AuthenticatedContextResolver，未认证/未授权请求被拒绝
- [ ] 生产应用登录角色非 superuser/owner/BYPASSRLS，且只可 SET ROLE 到最小权限角色
- [ ] 每张业务表均有经评审的 FORCE RLS policy 和 SELECT grants
- [ ] 生产数据库版本/方言、视图、分区、函数与连接池复用完成安全测试
- [ ] Agent runtime 所有工具调用只能通过 AgentToolGateway
- [ ] 提示注入不能改变授权结果或调用未批准工具
- [ ] 日志、追踪、评测样本无明文敏感数据
- [ ] 密钥管理、轮换、审计、保留和应急流程经过评审

任何验收项未完成，不得标记为可处理真实银行客户数据。
