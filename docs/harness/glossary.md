# 专业术语词典（中英双语）

> 本词典采用“中文名称（English Term）”统一口径，每条均提供**通俗解释**、**准确技术定义**、**本 Harness 中的具体应用**及**易混淆概念辨析**。

---

### 1. 智能体运行底座（Harness）
- **通俗解释**：包裹在大模型大脑外面的“工作台、工具箱、操作手册和安检系统”。
- **技术定义**：托管大语言模型的宿主运行时与工程编排框架，负责上下文注入、工具调度、子代理协作、权限边界与生命周期钩子执行。
- **本 Harness 应用**：本机由 Antigravity 宿主 + `eng-flow`、`agy-dart` 等 6 项已启用插件共同构成。
- **易混淆对比**：区别于**大模型本体（LLM）**——模型只是推理引擎，Harness 决定它能调用哪些工具以及受哪些硬护栏约束。
- **相关章节**：[主手册入口](README.md)、[系统架构](architecture.md)。

### 2. 软规范（Rules / Soft Guardrails）
- **通俗解释**：贴在桌边的“工作守则说明书”，靠 AI 读进去之后自觉照着做。
- **技术定义**：通过 `AGENTS.md` 等 Markdown 规则文件注入模型上下文的行为指导与优先级约定。
- **本 Harness 应用**：仓库根目录 `AGENTS.md` 及 3 个全局插件的 `rules/AGENTS.md`。
- **易混淆对比**：区别于**硬闸门（Hooks / CI）**——软规范可能被大模型遗忘或走捷径绕过，而硬闸门靠脚本退出码强制拦截。

### 3. 技能（Skill）与渐进披露（Progressive Disclosure）
- **通俗解释**：书架上按主题分好的“专项操作手册”，平时只露个书脊标题，真遇到对应任务才抽出来翻全文。
- **技术定义**：封装特定领域流程的 `SKILL.md` 及附带参考/脚本目录；宿主启动时仅注入名称与简介，触发后再按需加载正文以节省上下文窗口（Context Window）。
- **本 Harness 应用**：`eng-flow` 含 46 个 Skills，其中 16 个标有 `disable-model-invocation: true`（仅用户显式 `/命令` 触发）。
- **相关章节**：[组件清单](component-inventory.md)。

### 4. 钩子（Hook）与硬闸门（Hard Gate）
- **通俗解释**：装在每个关键动作前后的“自动感应安检门”，不达标直接亮红灯拦下。
- **技术定义**：挂载在宿主生命周期事件（`SessionStart`、`PreToolUse`、`PostToolUse`、`PreInvocation`、`Stop`）或 Git 事件（`pre-commit`、`commit-msg`、`pre-push`）上的确定性执行脚本。
- **本 Harness 应用**：`execution-gate`（`agate.py` + `gate_core.py`）、`ponytail-mode`、`agy-dart-lifecycle` 及 `.pre-commit-config.yaml`。
- **相关章节**：[Hooks 与硬闸门百科](components/hooks-and-gates.md)。

### 5. 失败即阻断（Fail-Closed）与故障放行（Fail-Open）
- **通俗解释**：安检机坏了或看不清行李时，**Fail-Closed** 是“宁可拦下人工复查也绝不放行”，**Fail-Open** 是“先放行以免把整个通道彻底堵死”。
- **技术定义**：Fail-Closed 在规则判定失败、证据缺失或输入无法归类时默认拒绝通过；Fail-Open 在外围监控异常时不阻断主流程。
- **本 Harness 应用**：文档同步门禁（`docs_governance.py`）、技能发布门禁（`SKILL_RELEASE_GATE`）、不可解码命令拦截（`R7-ENC`）均严格 **Fail-Closed**；外围日志/输出过滤钩子 `agy-dart-lifecycle` 则为 **Fail-Open**。

### 6. 模型上下文协议（MCP / Model Context Protocol）
- **通俗解释**：AI 连接外部软件、代码库和云端服务的“USB-C 通用标准插头”。
- **技术定义**：标准化大模型宿主与外部工具服务端（MCP Server）通信的 JSON-RPC 协议，支持工具发现、参数校验与受控调用。
- **本 Harness 应用**：`agy-dart_fast`、`agy-dart_context`、`github`、`serena`、`markitdown` 共 5 个 MCP Servers。
- **相关章节**：[MCP、Rules 与插件百科](components/mcp-rules-and-plugins.md)。

### 7. 子代理（Subagent）与原生工作流编排（`run_workflow`）
- **通俗解释**：子代理是主 Agent 派出去干单一专活的“分身”；`run_workflow` 是用 Python 代码写死的“多工种流水线剧本”。
- **技术定义**：`invoke_subagent` 启动具备独立上下文窗口的委托代理；`run_workflow` 通过 `phase`、`agent`、`parallel`、`pipeline` 原语和必填 JSON Schema 确定性编排多代理协作。
- **本 Harness 应用**：`self`/`research`/`browser`/`image-generator`/`User-Advocate` + `workflows/code_review_workflow.py` & `skill_eval_workflow.py`。

### 8. 熔断机制（Circuit Breaker）
- **通俗解释**：电路过载时的“自动跳闸开关”——连续修两次还是同一个报错，强制跳闸停手，防止盲目打补丁越改越乱。
- **技术定义**：`execution-gate` 在 `PostToolUse` 中追踪相同验证命令指纹的连续失败次数，满 2 次后状态切换为 `CIRCUIT_OPEN`，阻断后续代码编辑直至实证检验前提或人工/命令重置。

### 9. 零漂移同步（Zero-Drift Sync）
- **通俗解释**：确保“源码仓库里的设计稿”和“本机软件里正在跑的文件”一字节都不差。
- **技术定义**：`scripts/install_plugin.py` 对受管插件资产逐文件计算 SHA-256 哈希，自动同步新增/修改、清理多余残留文件并校验 100% 一致。

### 10. 持续集成（CI）与必需状态检查（Required Status Check）
- **通俗解释**：GitHub 云端自动请来的“独立考官”，而 Required Status Check 是仓库大门的“电子锁”——考官没给及格章，合并按钮直接锁死点不动。
- **技术定义**：通过 `.github/workflows/*.yml` 在远端隔离容器运行自动化测试/治理校验，并在 GitHub Branch Protection 或 Rulesets 中将该检查项设为合并前置硬条件。
- **易混淆对比**：**仅仅写了 CI 的 `.yml` 文件 ≠ 启用了合并保护**；必须同时在 GitHub 仓库保护规则中强制要求该检查通过。

### 11. 测试驱动开发（TDD / Test-Driven Development）与爆炸半径（Blast Radius）
- **通俗解释**：TDD 是“先写考卷（测试）再写答案（代码）”；爆炸半径是“改了这一块，顺藤摸瓜查清还会波及哪些下游功能”。
- **本 Harness 应用**：分别由 `tdd` 和 `blast-radius` 技能落地。

### 12. 架构决策记录（ADR / Architecture Decision Record）
- **通俗解释**：记录“当初为什么选方案 A 而不选方案 B”的历史档案卡。
- **本 Harness 应用**：存放在仓库 `docs/adr/` 目录，由 `domain-modeling` 技能规范格式。
