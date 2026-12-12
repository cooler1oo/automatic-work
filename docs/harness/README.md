# Harness 完整使用与学习手册（主入口与项目总览）

> **目标仓库**：`cooler1oo/automatic-work`（Antigravity 原生工程工作流插件 `eng-flow` v1.0.0）  
> **文档性质**：本项目最高优先级核心资产，受**双层强制文档同步闸门**保护（Harness 内部 Stop 钩子 + GitHub CI 必需检查）。  
> **阅读对象**：日常使用 Harness 推进任务、但不需要具备专业软件工程背景的使用者。

---

## 一、项目总览与核心入口（先看这张表）

如果你第一次打开这套手册，或者只想快速找到需要的页面，直接从下面进入：

| 我现在想做什么 | 直接打开 | 包含内容 |
|---|---|---|
| **先搞懂整个系统是什么** | 本文（下方「系统入门」） | Harness 概念、工作流全貌、人机分工 |
| **看懂系统结构和组件关系** | [architecture.md](architecture.md) | 架构图、生命周期流程图、四层防线、模块依赖边界 |
| **按名字查某个组件** | [component-inventory.md](component-inventory.md) | 112 个核心组件的全局资产清单与状态索引 |
| **深入学每个组件怎么用** | [9 本组件百科总览](component-inventory.md#一快速分类统计) | 按类别拆分的 9 本组件百科（100% 覆盖） |
| **遇到具体任务不知选啥流程** | [workflows-and-scenarios.md](workflows-and-scenarios.md) | 场景驱动的工作流选择指南 + 场景↔组件双向索引 |
| **跟着做一遍端到端实操** | [tutorials.md](tutorials.md) | 可直接复制的提示词、命令与结果验收步骤 |
| **报错、卡住或被拦截了** | [troubleshooting.md](troubleshooting.md) | 按现象与组件分类的诊断方法与安全恢复 |
| **增删改组件、看门禁与回滚** | [maintenance-and-governance.md](maintenance-and-governance.md) | 系统巡检、增量维护、双层强制闸门与紧急例外 |
| **遇到看不懂的英文/技术词** | [glossary.md](glossary.md) | 中英双语专业术语词典（通俗解释 + 准确定义） |
| **按顺序系统学会整套体系** | [learning-path.md](learning-path.md) | 5 阶段学习路线 + 自检题 + 日常速查表 |
| **看最近改了什么、对我有没有影响** | [CHANGELOG.md](CHANGELOG.md) | 版本历史与面向使用者的通俗变更摘要 |
| **刚接手，怎么开始日常使用** | [HANDOVER.md](HANDOVER.md) | 使用者交接指南（5 分钟上手日常排查与巡检） |
| **查看本项目验收证据** | [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md) | 目标达成表、实测证据、双层闸门状态与客观限制 |

### 当前知识体系与双层闸门状态一览

- **纳管组件总数**：112 个核心组件（46 个 `eng-flow` 仓库技能 + 9 个本机全局/Agent 技能 + 4 组 Hooks + 2 个原生编排器 + 5 类 Agent/Subagent + 6 个已启用插件配置 + 4 份活跃 Rules + 5 个 MCP Servers + 24 个可执行脚本 + 4 份专家检查清单 + 3 条 GitHub CI 流水线），另明确列出 17 个 Antigravity 平台内置技能的边界说明。
- **第一层闸门（Harness 内部）**：已集成至 `modules/execution-gate/scripts/gate_core.py` 的 `Stop` 钩子（通过 `scripts/install_plugin.py` 同步至本机 `~/.gemini/config/plugins/eng-flow/`，当前同步状态见 [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md)）。改了工作流却没同步文档时，Agent 无法正常结束任务。
- **第二层闸门（GitHub 独立合并）**：`.github/workflows/docs-governance.yml` 独立运行 `scripts/docs_governance.py` 校验 Git Diff 与文档一致性；详见 [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md) 中的实际保护状态与实测记录。

---

## 二、系统入门与全局认知

### 2.1 Harness 是什么？

- **通俗解释**：大模型（LLM）就像一位知识渊博但两手空空的“大脑”；**Harness（智能体运行底座 / 宿主框架）** 就是给这个大脑配上的手脚、工具箱、工作流程手册和安全护栏。没有 Harness，大模型只能聊天；有了 Harness，它才能读写文件、运行测试、查 GitHub、按流程拆解任务，并且在可能做错事时被安全机制拦住。
- **准确技术定义**：Harness 是包裹在大语言模型外层的运行时环境与工程编排层，负责上下文注入（Rules）、按需能力加载（Skills）、外部工具调用（MCP / Built-in Tools）、多代理协作（Subagents / Workflows）以及确定性生命周期拦截（Hooks）。
- **类比边界**：可以把 Harness 理解成“带安全锁和标准操作手册的智能工作台”，但要注意它不是固定死板的传统软件——大脑（模型）仍会根据现场情况自主判断，因此才需要不依赖模型自觉的**硬闸门（Hooks / CI）**来兜底。

### 2.2 当前这套 Harness 的主要用途是什么？

你本机运行的是 **Antigravity** 宿主环境，核心装载了本仓库（`cooler1oo/automatic-work`）维护的 **`eng-flow` v1.0.0** 工程工作流插件，以及 `agy-dart`、`antigravity-zh-prompt`、`user-preferences`、`obsidian-prism`、`swarm` 等配套插件。它主要解决四类核心问题：

1. **避免“一上来就乱改代码”**：用 `eng-flow` 把任务按规模自动分为 **S / M / L 三档**，小改动快跑，大改动先访谈、先设计、先拆单再编码。
2. **避免“AI 嘴上说修好了，实际没跑通”**：通过 `execution-gate`（执行硬闸门）强制要求“改前先调查”“改完必须跑真实测试”“连错 2 次自动熔断止损”。
3. **避免“AI 过度设计、写一堆废代码”**：通过 `ponytail` 精简约束层控制最小完整改动，防止过度抽象。
4. **避免“系统越迭代越没人懂”**：通过本手册与 `scripts/docs_governance.py` 双层文档同步闸门，保证工作流一变、说明书必同步。

### 2.3 核心组成部分分别扮演什么角色？

| 组成部分 | 英文原词 | 通俗角色 | 举个本系统的真实例子 |
|---|---|---|---|
| **规则** | Rules | 贴在桌边的“长期工作守则”（软规范） | `AGENTS.md`（强制中文回复、先实证再交付） |
| **技能** | Skills | 按需翻阅的“专项操作手册” | `eng-flow`（总路由）、`tdd`（先写测试再写代码）、`code-review`（代码评审） |
| **钩子** | Hooks | 装在操作台上的“自动感应安检门”（硬闸门） | `execution-gate`（未测不许结束、危险命令拦截） |
| **插件** | Plugins | 把规则、技能、钩子打包在一起的“功能模块盒” | `eng-flow`（工程主插件）、`agy-dart`（高速工具与上下文优化） |
| **子代理** | Subagents | 主 Agent 派出去干专门活的“分身助手” | `research`（只读调研）、`browser`（浏览器验收）、`User-Advocate`（用户代言人） |
| **原生编排器** | Workflows (`run_workflow`) | 用 Python 代码写死的“多代理流水线剧本” | `workflows/code_review_workflow.py`（双轴并行评审） |
| **外部工具连接** | MCP Servers | 让 Agent 连接外部软件和服务的“标准插头” | `github`（操作 GitHub）、`serena`（代码语义导航）、`agy-dart_fast`（批量读写） |
| **脚本与契约** | Scripts & Contracts | 确定性执行的命令行程序与数据格式标准 | `scripts/install_plugin.py`（零漂移同步）、`contracts/schemas/*.json` |

### 2.4 一个任务从提出到完成，通常经历什么？

以你在对话框里提出一个中等工程需求为例，系统内部会经历以下 6 个阶段：

1. **会话启动（自动）**：`SessionStart` 钩子自动运行——`agy-dart` 注入工作区快照，`ponytail-mode` 注入精简模式约束，`execution-gate` 清理并初始化本轮验证状态机，4 份 `AGENTS.md` 规则注入上下文。
2. **意图识别与路由（自动）**：主 Agent 读到你的需求后，匹配 `eng-flow` 技能，根据改动范围自动定档（S 级快速闭环 / M 级标准设计实现 / L 级多工单并行，或走 `skill-engineering` 技能工程线）。
3. **对齐与设计（人机协作）**：如果是新功能或有歧义的需求，系统会触发 `grill-with-docs` 与你对齐目标；跨模块改动会调用 `architect` 锁定接口，并派一个独立上下文的 `User-Advocate`（用户代言人）站在非技术用户视角审方案。
4. **调查与实现（自动 + 硬闸门保护）**：每调用一次读写/命令工具，都会先过 `PreToolUse` 安检门（没先读文件不许改代码、危险命令直接拦截、主分支保护）；工具执行完后 `PostToolUse` 自动记录改动了哪些文件、有没有跑过真实测试、是否连续失败 2 次触发熔断。
5. **实证验证与文档同步（自动 + 强制）**：运行 `ruff`、`mypy`、`pytest` 等真实检查；如改动涉及工作流组件，必须同步增量更新 `docs/harness/` 下对应手册与 `CHANGELOG.md`。
6. **结束前总检与交付（硬闸门拦截）**：当你看到 Agent 准备结束回答时，`Stop` 钩子会自动检查：① 改过的代码是否跑过真实测试；② 工作流改动是否通过 `scripts/docs_governance.py` 文档同步检查。任一不通过，系统直接拦截并要求 Agent 补齐，通过后才正式交付给你。

### 2.5 人机分工：哪些自动完成，哪些需要你参与？

| 事务类型 | 由谁主导 | 你需要做什么 |
|---|---|---|
| 检索文件、读代码、拆解技术步骤、选工具 | **系统自动** | 无需干预，可通过状态栏观察进度 |
| 跑测试、格式检查、文档一致性校验、防止误删 | **系统自动（硬闸门）** | 若被拦截，系统会提示原因并自动修复或向你说明 |
| 明确“要做什么产品功能、解决什么痛点” | **需要你拍板** | 回答 `grill-with-docs` 的关键产品问题 |
| 合并 PR 到 `main`、改 GitHub 保护规则、删重要数据、涉密钥或费用 | **必须你授权** | 审阅风险与证据后明确回复同意 |
| 触发“受控紧急例外”临时跳过文档同步 | **必须你授权** | 明确批准例外原因与后续补偿工单，Agent 不可自批 |

---

## 三、调查范围与边界说明

本手册的调查对象为**当前实际运行的 Antigravity Harness 及本仓库 `cooler1oo/automatic-work` 所承载的工作流体系**（核查基线：本机 `~/.gemini/config/` 与仓库 `main` 分支）。

- **纳入全量盘点（112 项）**：`eng-flow` 仓库全部 46 个 Skills、2 个原生编排器、24 个可执行脚本、4 份专家清单、3 条 CI 流水线、工作区 `AGENTS.md`、`.pre-commit-config.yaml`、`hooks.json`、`plugin.json`；以及本机已启用的 5 个全局插件、3 份全局插件 Rules、1 组全局插件 Hooks、5 个 MCP Servers、9 个全局/Agent 散装 Skills、5 类运行时子代理。
- **明确排除深入展开（仅边界索引）**：Antigravity 应用自带的 17 个内置通用 Skills（位于 `~/.gemini/antigravity/builtin/skills/`），仅在 [skills-global-and-builtin.md](components/skills-global-and-builtin.md) 中列出清单并重点解释与当前工作流直接相关的 4 个（`run-workflow`、`agy-customizations`、`plugin`、`swarm_*`），不无限扩展平台底层通用能力。
- **未纳入范围**：历史上已废弃或未启用的旧插件目录、本机临时缓存（`.pytest_cache`、`.mypy_cache`、`.scratch`）、以及任何包含密钥/Token/个人隐私的配置文件内容。
