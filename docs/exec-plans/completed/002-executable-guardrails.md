# 002 — 第二阶段：可执行安全与质量护栏

状态：Completed（GitHub Actions 已通过）  
日期：2026-12-07

## 目标

把第一阶段的安全/质量文档要求转化为可调用、可测试的运行时护栏；在业务 Agent 和真实银行数据接入前提供最小闭环。

## 范围与交付

- SQLGlot AST allowlist：只接受受限 SELECT、白名单表/列/函数、命名参数、LIMIT 上限，并注入服务端租户条件。
- SQLite 只读执行器：`mode=ro` 文件打开入口、`query_only`、SQLite authorizer、进度超时、最大返回行数和审计事件。
- 工具权限门：工具注册表、scope 校验、参数白名单/类型校验、禁止模型覆盖可信身份字段；授权后的参数映射为只读。
- 结构化 JSON 审计事件，避免记录 SQL、Prompt、参数值和结果行。
- 版本化合成 SQL 策略评测集与命令行评测入口。
- 对应单元/集成/评测测试与 CI 依赖安装。

## 重要边界

- `TenantContext` 只能由未来的认证/授权中间件基于可信身份创建；当前仓库尚未实现认证、会话管理或权限目录。
- SQL 策略当前是 SQLite 方言和受限 SELECT 子集，不能直接套用到 PostgreSQL 或其他仓库。
- SQLite 只读执行器是可运行参考实现，不是生产数据库驱动、连接池、RLS 或行列级授权平台。
- 表列白名单必须由可信元数据配置，不能从模型输出或用户请求动态扩张。
- 本阶段没有真实 LLM、Agent workflow 或真实数据连接。

## 验收

- [x] 实现 SQL AST 校验及租户谓词注入。
- [x] 实现只读执行边界和超时/行数限制。
- [x] 实现工具权限 allowlist。
- [x] 实现脱敏结构化审计事件。
- [x] 建立合成策略评测数据集和测试。
- [x] 更新架构、安全、可观测性、评测和技术债文档。
- [x] 远端 GitHub Actions CI 通过（PR run #86；Ruff、compileall、16 个测试、Harness contract 和 10 条 SQL policy eval 全部成功）。
- [ ] 由安全/数据负责人评审后，方可把这些护栏接入真实身份与数据库系统。

## 验证记录

本执行环境无法联网安装 SQLGlot，因此本地 SQLGlot 相关测试被显式 skip；本地 `compileall` 成功，5 个不依赖 SQLGlot 的单元测试通过，Ruff 未在本地运行。GitHub Actions PR run #93（当前最新提交） 已使用 Python 3.12、SQLGlot 29.0.1 和 Ruff 0.17.6 完成验证：Ruff 通过、compileall 通过、16/16 测试通过、Harness contract 通过、SQL policy eval 10/10（score=1.0）。
