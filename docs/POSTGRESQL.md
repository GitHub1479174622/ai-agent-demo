# PostgreSQL 只读执行与 RLS

## 角色分离

至少使用三类身份：

| 身份/角色 | 用途 | 权限 |
|---|---|---|
| Migration owner | 发布迁移 | DDL；不作为应用运行身份 |
| data_agent_authz_reader | 查询租户成员关系 | 仅读取 authz membership；RLS 限制为当前 subject |
| data_agent_reader | Agent 业务数据查询 | 对批准业务表 SELECT；不得拥有表、不得 BYPASSRLS |

应用登录角色不是 superuser、不是表 owner、没有 BYPASSRLS。仅授予它连接数据库及 SET ROLE 到对应 NOLOGIN 运行角色的权限。身份目录和业务查询建议使用独立 DSN/连接池。

## 初始化成员目录

使用数据库管理员执行：

psql "$MIGRATION_DSN" -v ON_ERROR_STOP=1 -f migrations/postgres/0001_tenant_memberships.sql

随后按部署登录角色单独授予成员关系，例如：

GRANT data_agent_authz_reader TO app_authz_login;

请勿将迁移 owner 或 superuser DSN 配置为应用运行凭据。

## 业务表的 RLS 模板

以下为模板，不是可盲目执行的通用迁移。DBA 必须按真实 schema/table/tenant key 手工评审：

CREATE ROLE data_agent_reader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

GRANT USAGE ON SCHEMA analytics TO data_agent_reader;
GRANT SELECT (customer_name, segment, tenant_id) ON analytics.customers TO data_agent_reader;

ALTER TABLE analytics.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.customers FORCE ROW LEVEL SECURITY;

CREATE POLICY customers_tenant_read
ON analytics.customers
FOR SELECT TO data_agent_reader
USING (tenant_id = current_setting('app.tenant_id', TRUE));

GRANT data_agent_reader TO app_data_login;

实际表应有非空、受约束的租户列；策略需逐表覆盖分区、视图、物化视图和关联表。视图应使用安全的 invoker 权限语义，避免 owner 绕过 RLS。禁止为方便而授予 BYPASSRLS、表 owner 或超级用户。

## 执行事务

PostgresReadOnlyExecutor 对每次查询：

1. 用 SQLGlot 的 PostgreSQL dialect 解析并验证候选查询，注入租户谓词。
2. 从连接池取连接并开始事务。
3. 首先执行 SET TRANSACTION READ ONLY。
4. 在事务本地设置只读角色、search_path、app.tenant_id、statement_timeout 和 lock_timeout。
5. 通过 psycopg 命名参数执行 AST 生成的 SQL。
6. 最多读取 max_rows + 1 行，以检测超限并拒绝返回。
7. 事务结束后清理连接状态并写脱敏审计事件。

PostgreSQL 方言的 SQLGlot named placeholder 与 psycopg named parameters 使用兼容的 %(name)s 形式；不要把参数值格式化进 SQL 字符串。

## 边界与限制

- 本阶段提供 PostgreSQL 连接池/角色/RLS 执行适配器和 CI 集成测试；生产数据库仍需 DBA 建立真实表权限、RLS policy、备份和容量策略。
- CI 为测试使用 postgres 管理账号作为连接登录身份，再显式 SET ROLE 到受限角色；生产绝不可沿用此测试 DSN。
- PostgreSQL RLS 是纵深防御，不替代 AST allowlist、参数绑定和 SELECT-only 执行边界。
- app.tenant_id 是事务本地变量；只有所有模型 SQL 都必须经过受限 AST 执行器时，才能把它作为可信 RLS context 使用。禁止向模型开放任意 SQL、set_config、存储过程或原始连接。
- 正式上线还需要目标数据库版本、扩展、驱动、RLS policy、角色继承、视图 owner 和连接池复用专项安全评审。
