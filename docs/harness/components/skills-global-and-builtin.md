# 组件百科：全局散装技能与平台内置技能边界

> 本页覆盖安装在你本机用户目录（`~/.gemini/config/skills/`、`~/.agents/skills/`）中的 **9 个独立技能**，以及 Antigravity 平台自带的 **17 个内置技能**的调查边界说明。

---

## 一、本机全局技能（`~/.gemini/config/skills/`，7 个）

这些技能独立于 `eng-flow` 插件之外，跨所有项目全局生效（状态均为 `enabled-active`）：

| 技能名 | 通俗职责 | 适用场景与触发方式 | 核查状态 |
|---|---|---|---|
| `ai-era-ci` | AI 时代四阶段 CI 改造专家 | 把项目 CI 拆成「本地 pre-commit / PR 只跑相关测试 / main 全量 / 灰度开关」；本仓库的 `.github/workflows/pr-fast.yml` 与 `main-full.yml` 即源于此架构。说“帮我改 CI”或 `/ai-era-ci` 触发。 | `static-verified` |
| `algorithmic-art` | p5.js 生成艺术创作 | 用代码创作带随机种子和交互参数的生成艺术（流场、粒子系统等）。 | `static-verified` |
| `humanizer-zh` | 中文去 AI 味润色 | 清理中文文章与文档中的空话、模板腔与重复表达，保留事实和作者声音。 | `static-verified` |
| `lucide-icons` | Lucide 图标检索与定制 | 搜索、下载、改色/改线宽并生成 TypeScript React 图标组件。 | `static-verified` |
| `mermaid-diagrams` | Mermaid 图表专家 | 绘制流程图、时序图、类图、ER 图等技术可视化图表（本手册架构图即采用标准 Mermaid）。 | `static-verified` |
| `ui-styling` | shadcn/ui + Tailwind 界面样式 | 构建可访问的响应式界面、深色模式、组件样式与设计系统。 | `static-verified` |
| `ui-ux-pro-max` | UI/UX 设计智能库 | 内置 80 种风格、194 套配色、74 组字体搭配和 141 条 UX 准则，用于页面与交互设计评审。 | `static-verified` |

---

## 二、Agent 扩展技能（`~/.agents/skills/`，2 个）

| 技能名 | 通俗职责 | 适用场景与注意边界 | 核查状态 |
|---|---|---|---|
| `hindsight-coding-agent` | Hindsight 长期记忆日常使用 | 管理你本机带 🧠 标识的 Hindsight 跨会话记忆（存入记忆、查询记忆页、纠错）。说“帮我记进 hindsight”触发。 | `static-verified` |
| `hindsight-coding-agent-setup` | Hindsight 记忆插件安装与排障 | 安装升级 Hindsight、调整仓库 opt-in/out、bank 名称，或在记忆同步卡住时排查日志和后台守护进程。 | `static-verified` |

---

## 三、Antigravity 内置技能边界说明

> 路径：`~/.gemini/antigravity/builtin/skills/`（共 17 个平台内置通用技能，作为边界外参考列出）。

**边界声明**：以下 17 个技能随 Antigravity 应用本体内置提供，属于通用平台能力，不归本仓库维护。为防止调查无限发散，此处列出真实清单，并重点解释与当前工作流直接相关的 4 项：

### 与当前工作流直接相关的内置技能（4 个）
1. **`run-workflow`**：教 Agent 编写与运行原生 Python 多智能体编排脚本（`phase` / `agent` / `parallel` / `pipeline` / `call_tool`）。本仓库的 `workflows/code_review_workflow.py` 与 `workflows/skill_eval_workflow.py` 直接建立在此协议之上。
2. **`agy-customizations`**：Antigravity 定制体系权威参考（解释 Rules / Skills / Plugins / Hooks / MCP 的发现路径与加载优先级）。
3. **`plugin`**：管理与创建插件（打包、启用、禁用、卸载），当你要把一组零散配置打包成插件时使用。
4. **`native_swarm` / `native_swarm_coordination` / `swarm_pane` / `swarm_monitor` / `swarm_narrator`**：`/swarm` 多代理蜂群协作面板配套技能（`eng-flow` 的 `swarm` 协作模式仅在用户显式输入 `/swarm` 时启用，平时禁止模型私自开启）。

### 其余平台通用内置技能（9 个，按需了解即可）
`antigravity_guide`（Antigravity 官方使用指南）、`automation`（定时/周期后台自动化 `/schedule`）、`conversations`（通过本地 HTTP 接口管理历史会话）、`generative_ui`（对话内交互式 HTML 小组件）、`mcp-app-development`（开发带 UI 的 MCP App）、`migrate-agent-settings`（从 Claude Code/Cursor/Codex 迁移配置）、`migrate-workflows`（旧版 workflow 迁移到现代 skills）、`permissioned-github`（权限受控的 GitHub 操作）、`ui-plugin-navigation`（在侧边栏打开 UI 插件面板）。
