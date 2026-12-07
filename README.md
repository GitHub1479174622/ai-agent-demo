# AI数据分析与经营决策Agent

## 产品名称：趣米 Data Agent

让不懂 SQL 的银行管理人员、营销经理和政府项目负责人，通过自然语言查询业务数据、分析经营情况、发现问题并获得决策建议。

项目规划涉及用户、商户、优惠券、活动、领取、核销、消费交易和用户行为等数据。核心流程包括问题理解、指标识别、权限检查、SQL 生成与安全校验、只读查询、分析、可视化和证据化建议。

## 技术方向（规划）

- Vue 3
- Python、FastAPI
- LangGraph
- Text2SQL
- PostgreSQL、Redis、Milvus
- BI 图表组件
- LLM 评测与 SQL 安全校验

## Harness Engineering

本仓库采用 Agent-first 工程方式：人类定义目标、边界和验收标准，Agent 在可观察、可验证的环境中执行。

### Agent 开发入口

- [AGENTS.md](AGENTS.md)：Agent 工作入口与操作规则
- [ARCHITECTURE.md](ARCHITECTURE.md)：架构分层和依赖边界
- [docs/README.md](docs/README.md)：工程知识库索引
- [docs/SECURITY.md](docs/SECURITY.md)：数据与 SQL 安全基线
- [docs/QUALITY_SCORE.md](docs/QUALITY_SCORE.md)：质量评分卡和改进方向

### 本地开发与质量检查

需要 Python 3.12+：

\`\`\`bash
python -m pip install -e ".[dev]"
make check
\`\`\`

也可分别执行 \`make lint\`、\`make test\`、\`make harness-check\`、\`make eval-policy\`。

### 当前能力与限制

第二阶段已提供 SQL AST 策略、SQLite 只读参考执行器、工具授权门、结构化审计事件及合成 SQL 策略评测骨架。这些模块尚未接入真实认证服务、Agent workflow 或生产数据库。当前不得接入真实银行客户数据；完整限制和上线门槛见 [安全基线](docs/SECURITY.md) 与 [技术债](docs/exec-plans/tech-debt-tracker.md)。
