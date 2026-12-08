# Agent 工作入口

本文件是导航，不是百科全书。按任务渐进式读取相关文档。

## 开始前
1. 阅读 [架构](ARCHITECTURE.md) 和 [文档索引](docs/README.md)。
2. 涉及身份、租户、SQL、模型或工具时，阅读 [安全基线](docs/SECURITY.md)、[认证指南](docs/AUTHENTICATION.md)、[PostgreSQL 指南](docs/POSTGRESQL.md) 和 [工具执行边界](docs/AGENT_TOOL_RUNTIME.md)。
3. 检查相关代码、测试和 Git 状态；区分已实现能力与规划。

## 工作闭环
1. 理解目标、范围、风险和验收标准。
2. 跨模块/高风险任务在 docs/exec-plans/active/ 建立执行计划。
3. 做最小、可审查的改动，保持分层和接口边界。
4. 运行 make check；只报告实际执行过的验证。
5. 同步文档、质量评分和技术债；完成计划移入 completed。

## 不可违反的约束
- TenantContext 只能来自可信认证/授权链，不能从用户或模型参数构造。
- JWT 固定验证受信任 issuer、audience、签名算法、过期时间和必要 claims；不能只 decode 不验签。
- 租户选择仅是 selector，必须再经服务端 membership directory 授权。
- 模型输出是不可信输入；SQL 必须经过目标数据库方言的 AST 策略校验和只读执行边界。
- 禁止 SQL 字符串拼接；使用参数绑定、每事务租户上下文和数据库 RLS。
- Agent tool call 必须经过 AgentToolGateway；不要把底层 executor、数据库连接、连接池或任意 Python callable 暴露给模型。
- 工具 registry 与 executor registry 必须完全匹配，拒绝未知工具、参数和 Scope。
- 不得把密钥、令牌、客户数据或生产数据写入代码、日志、测试样例和提交。
- 未经授权不得将银行客户数据发送给公共模型。
- 业务层不得依赖具体数据库驱动、LLM SDK 或 Web 框架。
- 新增行为必须有自动化验证；安全控制必须测试拒绝路径。
- 不得通过删除/跳过有效断言来让测试通过。

## 命令
- make check：lint、compile、unit/integration tests、Harness contract 和 SQL policy eval。
- make test：单元/集成/评测用例；PostgreSQL 集成测试需要 TEST_POSTGRES_DSN。
- make lint：Ruff 静态检查。
- python scripts/check_harness.py：文档结构和链接检查。
- make eval-policy：运行合成 SQL 策略回归评测。

## 文档维护
架构变化更新 ARCHITECTURE.md；产品变化更新 docs/PRODUCT.md；身份/租户、数据库策略或工具执行变化更新 docs/SECURITY.md 与对应专题文档并增加测试。复杂任务维护计划与决策记录。
