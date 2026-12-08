# 技术债跟踪

| ID | 优先级 | 问题 | 影响 | 解除条件 | 状态 |
|---|---|---|---|---|---|
| TD-001 | P0 | 真实 IdP/JWKS/API middleware、token revocation 尚未接入 | 不能对真实用户提供生产身份保证 | 生产 IdP 配置、HTTP auth wiring、撤销与拒绝路径测试 | Partial |
| TD-002 | P0 | PostgreSQL adapter 有 RLS/只读测试，但业务表 policy/grants 和生产非超级用户 DSN 尚未配置 | 不可执行生产客户数据 SQL | DBA 对每张正式业务表创建 FORCE RLS/SELECT grants，生产角色验证 | Partial |
| TD-003 | P0 | AgentToolGateway 尚未接入真实 Agent workflow | 仍可能在应用层存在工具调用旁路 | 所有 Agent tool calls 统一经 Gateway，删除/封闭旁路 | Partial |
| TD-004 | P1 | 无 Agent/业务准确率评测 | 无法量化 Text2SQL 和回答质量 | 版本化业务评测集、人工标注与回归阈值 | Open |
| TD-005 | P1 | 有 JSON 审计事件但无集中运营能力 | 风险和故障无法持续监控 | 集中审计、指标/追踪、告警、保留与访问控制 | Partial |
| TD-006 | P1 | 缺少生产并发/成本/资源配额与事故运行手册 | 查询隔离和可用性不足 | 连接池预算、并发限额、成本阈值、runbook 和恢复演练 | Open |

优先级：P0 = 上线阻断；P1 = 下一阶段重要；P2 = 一般改进。关闭条目时附实现/测试证据。
