# Agent 工作入口

本文件是导航，不是百科全书。按任务渐进式读取相关文档。

## 开始前
1. 阅读 [架构](ARCHITECTURE.md) 和 [文档索引](docs/README.md)。
2. 涉及数据、SQL、模型或权限时，阅读 [安全基线](docs/SECURITY.md)。
3. 检查相关代码、测试和 Git 状态；区分已实现能力与规划。

## 工作闭环
1. 理解目标、范围、风险和验收标准。
2. 跨模块/高风险任务在 \`docs/exec-plans/active/\` 建立执行计划。
3. 做最小、可审查的改动，保持分层和接口边界。
4. 运行 \`make check\`；只报告实际执行过的验证。
5. 同步文档、质量评分和技术债；完成计划移入 completed。

## 不可违反的约束
- 权限、租户隔离、行列级控制、脱敏由可信服务端代码执行，不由 Prompt/模型决定。
- \`TenantContext\` 只能来自可信认证/授权层，不能从用户或模型参数构造。
- 模型输出是不可信输入；SQL 必须经过 AST 策略校验和只读执行边界。
- 禁止 SQL 字符串拼接；使用参数绑定和可信元数据约束表/列/行。
- 工具调用必须先经过 \`ToolPolicy\`，未知工具和参数一律拒绝。
- 不得把密钥、令牌、客户数据或生产数据写入代码、日志、测试样例和提交。
- 未经授权不得将银行客户数据发送给公共模型。
- 业务层不得依赖具体数据库驱动、LLM SDK 或 Web 框架。
- 新增行为必须有自动化验证；安全控制必须测试拒绝路径。
- 不得通过删除/跳过有效断言来让测试通过。

## 命令
- \`make check\`：lint、compile、tests、Harness contract 和 SQL policy eval。
- \`make test\`：单元/集成/评测用例。
- \`make lint\`：Ruff 静态检查。
- \`python scripts/check_harness.py\`：文档结构和链接检查。
- \`make eval-policy\`：运行合成 SQL 策略回归评测。

## 文档维护
架构变化更新 \`ARCHITECTURE.md\`；产品变化更新 \`docs/PRODUCT.md\`；安全变化更新 \`docs/SECURITY.md\` 并增加测试。复杂任务维护计划与决策记录。
