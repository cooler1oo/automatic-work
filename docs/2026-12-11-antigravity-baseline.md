# Antigravity 工作流明文规范与闸门基线档案

> **历史快照提示**：本文档为 2026-12-11 `eng-flow` 整合前的历史基线档案，仅作演进溯源保留；当前最新的 Harness 架构、组件清单与双层强制门禁以 [docs/harness/README.md](harness/README.md) 为准。  
> **档案说明**：本文档盘点了在正式设计和搭建 Antigravity 新工作流之前，当前环境中已经生效的明文规范（软规范）、自动化拦截机制（硬闸门）、原生工作流协议以及本仓库的质量闸门配置。  
> **脱敏说明**：本仓库为公开仓库，文中所有本机绝对路径均以 `%USERPROFILE%` / `~` 代替，不包含任何账号凭据、主机名或私有标识。

---

## 1. Antigravity 定制体系与加载优先级

根据 Antigravity 内置定制规范（`agy-customizations`），所有可扩展能力分为五类：

| 类型 | 常见文件/目录 | 作用范围 | 用途说明 |
| :--- | :--- | :--- | :--- |
| **Rules（规则）** | `AGENTS.md`、`GEMINI.md`、`.agents/rules/*.md` | 层次化/按目录继承 | 约束编码风格、工作流程与协作边界 |
| **Skills（技能）** | `skills/<name>/SKILL.md` | 按需渐进加载 | 封装多步骤操作手册与特定任务流程 |
| **Plugins（插件）** | `plugins/<name>/plugin.json` | 打包单元 | 将一组 Rules、Skills、Hooks、MCP 打包管理 |
| **Hooks（钩子/闸门）** | `hooks.json` | 生命周期事件 | 在特定节点自动执行脚本（可注入上下文或强拦截） |
| **MCP Servers** | `mcp_config.json` | 外部工具集成 | 接入文件系统、GitHub、浏览器等扩展工具 |

### 加载优先级（从高到低）

当不同位置出现同名或冲突配置时，按以下顺序覆盖：

1. **工作区项目配置**：从当前目录向上查找至 `.git` 根目录（`.agents/`、各级 `AGENTS.md` / `GEMINI.md`）。
2. **工作区显式声明配置**：工作区 `skills.json` / `plugins.json`。
3. **全局本机配置**：`~/.gemini/config/`（Windows 下为 `%USERPROFILE%\.gemini\config\`）。
4. **应用内置配置**：随 Antigravity 打包的内置 Skills。
5. **全局显式声明配置**：全局 JSON 注册项。

### 关键机制

- **渐进披露（Progressive Disclosure）**：Skills 默认只暴露名称和简介，真正触发时才读取 `SKILL.md` 全文，避免撑爆上下文窗口；Rules 仅 `always_on` 无条件加载。
- **路径去重**：同一规则文件在同一轮对话中不会重复注入。

---

## 2. Antigravity 原生工作流（`run_workflow`）明文规范

当任务需要用代码编排多个智能体（循环、扇出并行、分阶段流水线、汇总校验）时，Antigravity 使用原生工具 `run_workflow` 执行 **Python（>= 3.8）** 脚本（单个简单委托任务则直接用 `invoke_subagent`）。

### 核心原语

| 原语 | 作用 |
| :--- | :--- |
| `phase(name)` | 划分阶段，UI 中将后续日志和智能体卡片归组到该阶段下 |
| `log(*args)` | 输出结构化进度日志到工作流结果和界面 |
| `agent(prompt, schema, role, type_name, workspace, model)` | 定义一个工作流智能体；`await agent(...)` 单次执行，或实例化后多次调用保持上下文 |
| `parallel(items, fn)` | 并发执行并按原顺序返回结果；**任一项失败会取消同组其余任务** |
| `pipeline(items, fn)` | 按顺序串行执行，逐项等待返回 |
| `call_tool(name, **args)` | 在脚本中直接调用允许的工具（不支持中途向用户弹窗确认，需人工审批的调用会被直接拒绝） |
| `trajectory(...)` | 读取工作流启动前的对话历史步骤（不含启动后新增步骤） |

### 必须遵守的硬性规则

1. **强结构化输出（`schema` 必填）**：每个工作流智能体都必须传入 JSON Schema，并通过调用 `finish` 工具返回符合 Schema 的结果；未调用 `finish` 即结束会导致工作流失败。
2. **隔离模式（`workspace`）**：
   - `inherit`：共享当前工作区（适合只读分析或串行步骤）。
   - `branch`：创建独立克隆工作区（适合并行改代码，避免互相覆盖）。
   - `share`：创建共享底层仓库存储的独立工作副本。
3. **上下文隔离**：工作流内各智能体互不可见，也看不到编排脚本本身，所有必要上下文必须通过 `prompt` 显式传入。
4. **入口与参数**：支持内联 `Script` 或文件 `ScriptPath`；通过 `Args` 传入 JSON 参数字典（脚本内以 `args` 读取），若为已保存工作流则会按 `workflow.json` 校验参数。

---

## 3. 当前生效的“软规范”（明文规则与优先级）

软规范通过 `AGENTS.md` 等规则文件注入到对话上下文中，指导 AI 的决策顺序与输出风格。

### 3.1 全局已启用插件与规则优先级

| 插件名 | 角色定位 | 核心约束摘要 |
| :--- | :--- | :--- |
| `mattpocock-skills` | **工程主工作流（最高业务优先级）** | 决定“做什么和按什么顺序做”（需求访谈、规格、拆单、TDD 测试驱动、代码评审、架构设计）。与 Ponytail 冲突时以 Mat 为准。 |
| `ponytail` | **从属精简约束层（默认 `full` 级别）** | 在 Mat 确定的范围内追求最小完整改动，不写多余抽象；末尾需用一两行说明未检查项与风险；不得削弱校验、安全、测试或擅自砍需求。 |
| `user-preferences` | **协作与沟通规范** | 专业术语须配通俗解释，客观理性不敷衍；常规技术自主推进，仅在重大方向、风险、凭证、费用、线上基础设施或不可逆操作时请用户拍板；工具/终端按场景择优（Windows 下 PowerShell 优先 `pwsh`）。 |
| `antigravity-zh-prompt` | **语言规范** | 思考、过程摘要与面向用户的回复全程使用简体中文；代码标识符、文件路径、命令行参数与报错原文保持英文。 |
| `agy-dart` | **工具与上下文优化规范** | 多点检索用批量工具、大文件按切片读取、超长日志用沙盒脚本提取，避免上下文膨胀。 |
| `agent-skills` | **专项检查清单** | 仅保留 4 项专家清单（安全加固、文档与 ADR、性能优化、CI/CD），作为工程门禁的检查输入。 |
| `obsidian-prism` / `swarm` / `chrome-devtools-plugin` | **UI、多代理协作与浏览器调试** | 分别提供界面动效/遥测、蜂群协作面板与 Chrome DevTools 调试能力。 |

### 3.2 本仓库常驻规范（`AGENTS.md`）

继承自 `ai-era-ci-template` Python 骨架：

- **优先级**：`正确性 = 安全 > 简单性 > 可维护性 > 性能`，不为低优先级跳过验证。
- **机械化优先**：凡是能靠静态检查（lint）、类型检查、密钥扫描拦住的规则，优先固化到 `.pre-commit-config.yaml` 和 CI 中。
- **实证完成**：改动后须跑通 `ruff check .`、`ruff format --check .`、`mypy`、`pytest`，绝不为绿灯删除或弱化断言。
- **Windows 兼容暗坑**：`scripts/related_tests.py` 必须保留 `.as_posix()`，避免 Windows 反斜杠路径与 `git diff` 失配导致漏跑测试。

---

## 4. 当前生效的“硬闸门”（Hooks 生命周期拦截器）

硬闸门由脚本和退出码确定性执行，不依赖 AI 自觉。目前全局 `hooks.json` 为空（`{}`），全部硬闸门由已启用插件注册：

### 4.1 `execution-gate`（第一层：全局对话执行闸门，强拦截）

- **挂载事件**：`SessionStart`、`PreToolUse(*)`、`PostToolUse(*)`、`Stop`
- **执行入口**：`python scripts/agate.py <event>`（纯 Python 标准库，零外部依赖）
- **核心拦截规则**：
  1. **高危命令拦截（R1~R7 / R7-ENC）**：禁止改写 Antigravity/WorkBuddy 安装目录的安装脚本、禁止强杀客户端进程、禁止对盘根/系统目录/用户家目录执行递归删除或格式化、禁止无法解码的 PowerShell 编码命令。
  2. **受保护路径拦截（`PROTECTED_PATH`）**：所有写/改操作经 Windows 安全路径归一化（解析软链接、去除 `\\?\` 前缀、统一大小写与分隔符）后校验，防止覆盖系统或客户端目录。
  3. **先调查再改（`INV`）**：修改已有代码或前端文件前，必须先读取过目标文件或通过搜索命中；新建文件和锁/快照文件豁免。
  4. **防绕过统一适配（Tool Adapter）**：原生工具与 `agy-dart_fast` 等 MCP 批量读写/编辑/检查工具走同一套校验与状态跟踪，无法通过换工具绕过。
  5. **改完必验状态机（`Stop` 拦截）**：
     - 任何代码或前端改动会立即作废此前的验证记录。
     - 区分真实测试（`test`）与静态检查（`static_check`）：项目有测试套件时不能只靠 lint 蒙混过关。
     - 拒绝 `|| true` 等掩盖失败退出码的命令，以及“收集到 0 个测试”的假绿输出。
     - 前端改动需经过浏览器验证（DevTools MCP / CDP / 内置浏览器子代理）。
     - 防死循环保护：同一未验证原因每会话最多拦 1 次，二次放行时写入审计记录并输出显式告警。

### 4.2 `agy-dart`（输出过滤与运行态看门狗，非阻塞型）

- **挂载事件**：`SessionStart`、`PreToolUse(run_command|read_file|view_file)`、`PostToolUse`、`PreInvocation`、`Stop`
- **作用**：对冗长命令行输出进行过滤压缩、监控上下文与 KV-Cache 占用、维护 Sidecar 卡顿看门狗状态；异常时默认 `fail-open`（放行，不阻塞正常执行）。

### 4.3 `ponytail`（模式动态注入钩子）

- **挂载事件**：`SessionStart`、`PreInvocation`
- **作用**：读取 `ponytail-state.json` 并在会话开始及调用前动态注入当前级别（`lite` / `full` / `ultra` / `off`）的约束文本。

---

## 5. 本仓库（`automatic-work`）质量闸门现状

本仓库基于模板 `ai-era-ci-template`（Python）创建，目前处于 **Public（公开）**、**未开启 GitHub 分支保护** 状态。

### 5.1 已启用：三阶段 CI 与本地提交前闸门

| 阶段 | 触发时机 | 检查内容 | 配置文件 / 状态 |
| :--- | :--- | :--- | :--- |
| ① 本地提交前 | 每次 `git commit` 前 | `ruff-check --fix`、`ruff-format` | `.pre-commit-config.yaml`（**已在本机 `pre-commit install` 启用**） |
| ② PR 快检查 | 提交 Pull Request 时（限时 5 分钟） | `ruff check .`、`ruff format --check .`、`mypy` + 仅跑受改动影响的测试（`scripts/related_tests.py`） | `.github/workflows/pr-fast.yml`（**已就绪**） |
| ③ 主分支全量 | 合入/推送到 `main` 后 | 全量 `pytest`（包含 `@pytest.mark.slow` 慢测试） | `.github/workflows/main-full.yml`（**已就绪**） |

> 建仓初始化时，本地已实测通过全部 4 项基础检查：`ruff check .`、`ruff format --check .`、`mypy`、`pytest`。

### 5.2 已启用：`execution-gate` 第二层项目级质量闸（`/project-checks`）

本仓库已通过 `execution-gate` 插件的 `checks/run.py --install` 完成签字接入（`--status` 全部 8 项绿灯），本地 Git 钩子已升级为 `pre-commit` / `commit-msg` / `pre-push` 三段拦截，额外启用了以下能力：

- 本地隔离版 `ruff-check` 与 `ruff-format`（零远端拉取依赖）
- 跨语言声明式架构分层边界检查（`layer_rules.toml` + `tools/eng_checks`）
- 提交规范与体积限制钩子（`commit-msg` 必须含格式/正文/验证说明、`commit-size`、`pre-push` 干净工作区检查）
- 设计文档“复用调研”表检查（`tools/doc_checks`）
- TS/JS 零依赖双轨守卫（如后续引入前端或 Node 脚本时自动生效）

---

## 6. 下一阶段设计 Antigravity 新工作流的对齐要点

在接下来导入 Gemini 网页端 Task 模式资料并设计新工作流时，需直接对齐以下约束：

1. **编排层选型**：多步骤/多角色编排优先落地为 Python `run_workflow` 脚本（可复用本仓库的 `pytest` / `ruff` / `mypy` 质量闸门），单次简单任务用 `invoke_subagent` 或封装为 `SKILL.md`。
2. **输出契约前置**：每个工作流节点在设计时就要明确 JSON `schema`，确保子智能体通过 `finish` 交付可机读、可校验的结果。
3. **兼容硬闸门**：凡涉及改代码的自动化步骤，流程上必须包含“先读/搜再改”和“改完跑真实测试”，避免触发 `execution-gate` 拦截。
4. **快慢测试分离**：新工作流的单元测试默认放快测试（PR 阶段秒级反馈），耗时较长的集成/端到端测试标记 `@pytest.mark.slow` 留到 `main` 全量阶段执行。
