# 项目架构

> 初始架构基线：当前仓库尚无业务实现。目标目录/能力不代表已经上线。

## 产品上下文
趣米 Data Agent 面向银行、营销管理人员和政府项目负责人，提供自然语言数据查询、分析、可视化和决策辅助。核心链路：问题理解 → 指标/范围识别 → 权限校验 → SQL 候选生成 → 确定性安全校验 → 只读执行 → 结果分析 → 证据化回答。

## 分层与依赖方向

| 层 | 职责 | 禁止事项 |
|---|---|---|
| API / Presentation | HTTP 接口、请求响应模型、认证上下文传递 | 直接拼 SQL、业务决策 |
| Application | 用例编排、Agent 工作流、事务边界 | 绑定具体 SDK |
| Domain | 业务概念、指标定义、领域规则 | 网络/数据库/框架调用 |
| Infrastructure | LLM、数据库、缓存、向量库适配器 | 绕过应用层暴露数据 |
| Evaluation / Observability | 评测、审计、日志/指标/追踪 | 记录明文敏感数据 |

依赖方向：Presentation → Application → Domain；Infrastructure 实现内层定义的端口/协议。

## 关键架构不变量
- 所有外部输入和模型输出在边界处校验；模型输出永远不可信。
- 模型提出计划，可信代码决定授权、SQL 策略和执行限制。
- 每次查询绑定主体、租户、数据范围、用途和审计上下文。
- 默认只读；强制超时、行数上限、资源配额。
- 回答区分事实、计算、推断和建议，并保留可追溯证据。
- 可观测性只记录脱敏元数据，不记录密钥、客户原始数据或敏感参数。

## 目标目录（按实际需求渐进建立）
```text
src/data_agent/{api,application,domain,infrastructure,evaluation}/
tests/{unit,integration,security,evaluation}/
docs/{design-docs,exec-plans}/
scripts/
```
不要为匹配目录而创建空模块；每个模块都必须有清晰职责和测试。

## 变更规则
跨层依赖、权限边界或查询执行策略变化，必须更新设计文档并附自动化测试。禁止只用注释或 Prompt 约束架构。