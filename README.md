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

## 安全原则
银行客户数据不得直接交给未经授权的公共模型。必须建设数据权限隔离、行列级权限控制、SQL 安全校验与只读执行、敏感数据脱敏、查询审计、多租户隔离和结果可追溯机制。

---

## Harness Engineering

本仓库采用 Agent-first 工程方式：人类定义目标、边界和验收标准，Agent 在可观察、可验证的环境中执行。

### Agent 开发入口
- [AGENTS.md](AGENTS.md)：Agent 工作入口与操作规则
- [ARCHITECTURE.md](ARCHITECTURE.md)：架构分层和依赖边界
- [docs/README.md](docs/README.md)：工程知识库索引
- [docs/SECURITY.md](docs/SECURITY.md)：数据与 SQL 安全基线
- [docs/QUALITY_SCORE.md](docs/QUALITY_SCORE.md)：质量评分卡和改进方向

### 本地质量检查
需要 Python 3.12+：

```bash
python -m pip install -e ".[dev]"
make check
```

也可分别执行 `make lint`、`make test`、`make harness-check`。

### 当前阶段说明
当前仓库处于工程基线初始化阶段，尚未实现真实 Agent、数据库连接或模型调用。架构文档中的目标能力不代表功能已经上线。接入真实数据前必须完成 [安全验收](docs/SECURITY.md)。
