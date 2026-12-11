# 0001. 通用多语言自适应执行闸门与双层解耦架构

为使 `execution-gate` 成为跨 Python、TS/JS 及全栈混合项目的通用底层质量闸门，我们决定采用**“双层解耦 + 语言画像自适应 + 零依赖双轨通用守卫（Dual-Track Universal Guard）”**架构，并明确其威胁模型为**确定性防误操作与质量护栏（Guardrail）**，而非抵御恶意代码的操作系统级沙箱。

## Considered Options

- **方案 A（已拒绝）：按语言拆分为独立模板（`--profile py` / `--profile ts`）并强绑特定 Node 工具（如统一 Biome）**
  - 拒绝原因：全栈混合项目（前后端同仓）难以维护两套分裂配置；TS/JS 生态工具链差异大，强塞 Biome 会与项目已有的 ESLint/Prettier 冲突；在无 Node 环境或断网机器上容易安装失败。
- **方案 B（已拒绝）：在 Git 钩子（`pre-commit` / `pre-push`）中强校验 Agent 写入的 `last-green` 工作区哈希**
  - 拒绝原因：经红队审查证实，该设计会锁死脱离 Agent 手动提交的人类开发者，且在修改 `README.md` 或 `pre-commit` 自动格式化代码后会引发哈希不匹配自锁。
- **方案 C（已采纳）：统一多语言自适应模板 + 零依赖双轨扫描 + 对话层与 Git 层状态解耦**
  - 对话层（Hook）专注约束 Agent 的实时安全、先调查再改与验证闭环；项目级 Git 钩子（`/project-checks`）人机共用，专注快速确定性检查（Lint/Universal Guard/架构边界/提交纪律/文档规范），互不锁死。

## Consequences

- **正向收益**：任何 Python、TS/JS 或 Monorepo 混合项目均可通过统一入口开箱接入；即使未安装 ESLint/Biome 的新项目也能立刻获得零依赖的通用红线保护；原生工具与 `agy-dart` 等 MCP 工具经由统一 Tool Adapter 纳入同一套防线。
- **已知权衡**：零 Node 依赖下，TS/JS 的架构边界扫描不解析复杂的 `tsconfig.json` 路径映射与 barrel file 间接穿透，重度依赖图分析交由项目 CI 承担；`Stop` 钩子为防死循环保留单次拦截上限，但第 2 次放行强制写入审计标记与显式告警，不再静默放行。
