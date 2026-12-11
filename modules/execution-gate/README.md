# Antigravity Execution Gate

面向 Antigravity 的跨平台、确定性执行闸门插件。所有规则均由钩子脚本、退出码与项目检查器强制执行，不依赖提示词自觉或全局 `AGENTS.md` 注入。

## 架构简述

本插件采用**双层解耦架构**（详见 [ADR-0001](docs/adr/0001-universal-multilang-execution-gate.md) 与 [规格说明书](docs/specs/universal-execution-gate-spec.md)）：

1. **第一层：全局对话执行闸门（`hooks.json` + `scripts/agate.py` + `scripts/gate_core.py`）**
   - 自动挂载在 `SessionStart`、`PreToolUse`、`PostToolUse`、`Stop` 四个生命周期事件上。
   - 通过统一的 **Tool Adapter** 接管原生工具与已知 MCP 工具（如 `agy-dart_fast` 批量读/搜/改/检查及内置浏览器子代理），并采用 Windows 安全路径归一化管线防止受保护目录被覆盖。
   - 强制执行高危命令与混淆编码命令拦截、收紧的“先调查再改（INV）”规则（新建文件与锁/快照文件豁免），以及区分真实测试与静态检查的分层“改完必验”收尾闭环（单次拦截上限 + 二次放行审计告警）。
   - 仅使用 Python 标准库，零外部运行时依赖，钩子配置采用跨平台相对路径（`python scripts/agate.py <event>`）。

2. **第二层：多语言项目级质量闸（`skills/project-checks/` + `checks/run.py`）**
   - 手动按需安装到 Python、TS/JS 或全栈 Monorepo Git 仓库中，与 Agent 对话状态完全解耦，人机共用 Git 钩子（`pre-commit` / `commit-msg` / `pre-push`）。
   - 支持从任意子目录向上定位 `.git` 根并扫描一级子目录及 `apps/*`/`packages/*` 自动识别 **Language Profile**。
   - 内置零依赖的 TS/JS **Dual-Track Universal Guard**（`--mode guard`：密钥泄露与 `.env` 暂存、类型逃逸 `@ts-ignore`/`as any`、空 `catch {}`、`debugger;` 与前端越权导入 Node 服务端模块）、跨语言声明式分层边界（`layer_rules.toml`）、本地 `tsc`/Biome/ESLint 自适应（存在 `tsconfig.json` 但缺失 `tsc` 时显式告警而非静默跳过），以及提交纪律与文档复用调研检查。

## 环境要求

- Python >= 3.10（确保 `python` 在系统 `PATH` 中可用）
- 使用 `/project-checks --install` 安装 Git 钩子时需目标环境具备 `git` 与 `pre-commit`

## 安装方式

将本仓库克隆到 Antigravity 的全局插件目录（推荐）或工作区插件目录：

```bash
# macOS / Linux
git clone https://github.com/cooler1oo/antigravity-execution-gate.git ~/.gemini/config/plugins/execution-gate

# Windows (PowerShell)
git clone https://github.com/cooler1oo/antigravity-execution-gate.git "$env:USERPROFILE\.gemini\config\plugins\execution-gate"
```

安装完成后，在 Antigravity 的 Customizations 页面确认 `execution-gate` 已启用即可生效。`hooks.json` 不包含任何本机绝对路径，克隆到任意目录均可直接运行。

## `/project-checks` 用法

项目级质量闸仅在用户明确需要时手动执行，不会在日常对话中自动改写项目文件。

```bash
# 查看目标 Git 仓库（支持从 Monorepo 子目录向上定位 .git 根）的 Language Profile 与规则状态（只读，不修改项目）
python checks/run.py --status --target /path/to/repo

# 将多语言模板与 Git 钩子安装到目标仓库（需先安装 pre-commit；安装失败不会写入 adopted.json）
python checks/run.py --install --target /path/to/repo

# 运行跨语言声明式架构边界检查（Python + TS/JS 共用 layer_rules.toml）
python checks/run.py --mode arch --target /path/to/repo

# 运行零依赖 TS/JS 双轨通用守卫（密钥/.env/类型逃逸/空 catch/debugger/前端越权）
python checks/run.py --mode guard --target /path/to/repo

# 运行交付前全量自检（架构边界 + 通用守卫 + 工作区干净 + 已推送 + 自适应本地 tsc/Biome/ESLint；有 tsconfig.json 缺 tsc 时显式告警）
python checks/run.py --mode all --target /path/to/repo
```

在 Antigravity 对话中也可通过 `/project-checks` 技能按需触发上述检查。

## 开发与测试

```bash
# 安装开发与测试依赖（pytest、ruff）
pip install -e ".[dev]"

# 运行完整测试套件
pytest

# 运行代码静态检查
ruff check .

# 可选：安装本地提交前钩子
pre-commit install
```

CI 流程：
- **PR 快检查**（`.github/workflows/pr-fast.yml`）：执行 `ruff check .` 并通过 `scripts/related_tests.py` 运行受本次改动影响的快测试。
- **主分支全量测试**（`.github/workflows/main-full.yml`）：合并到 `main` 后执行 `ruff check .` 与完整 `pytest` 套件。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
