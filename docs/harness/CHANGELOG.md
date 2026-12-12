# Harness 知识基准版本历史与用户变更摘要

> **维护规则**：每次涉及工作流、技能、钩子、编排器、脚本或 CI 的变更，必须在顶部新增一条「面向使用者的变更摘要」（由 `scripts/docs_governance.py` 强制校验）。技术提交明细仍以 Git 历史为准，本文件面向使用者用大白话讲清“变了啥、对我有什么影响”。

---

## [v1.1.2] - 2026-12-12 — `/retro` 复盘沉淀：修复前端误判、接通云端架构/类型检查与刷新基线状态

### 面向使用者的变更摘要
- **本次发生了什么变化？**
  1. **修复 `execution-gate` 误把组件文档判成前端代码**：`gate_core.py` 的 `is_front()` 改为仅对真实前端后缀或前端目录下的源码文件生效，修改 `docs/harness/components/*.md` 不再误触发“缺少 Chrome DevTools 验证”拦截，并补齐回归测试。
  2. **接通已有但未上云的静态质量闸**：`.github/workflows/pr-fast.yml` 新增云端架构分层边界检查（`tools.eng_checks --arch`）与文档规则检查（`tools.doc_checks --changed`）；`pyproject.toml` 的 `mypy` 范围扩展至 `scripts/`、`workflows/`、`tools/`。
  3. **清理历史文档误导与刷新验收状态**：为 2026-12-11 两份旧基线文档顶部添加“历史快照”头标指向 [docs/harness/README.md](README.md)，并将 [ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md) 更新为 PR #1 已合入且 `main` 分支保护已生效的最新事实。
- **为什么变化？**
  执行 `/retro` 会话复盘，按“结构化自动化检查优先于散文”原则把复盘暴露的误判 Bug 与云端检查缺口一次性固化进代码与 CI。
- **哪些组件受到影响？**
  - 代码与配置：`modules/execution-gate/scripts/gate_core.py`、`modules/execution-gate/tests/test_verify_state_machine.py`、`.github/workflows/pr-fast.yml`、`pyproject.toml`。
  - 文档：`docs/2026-12-11-antigravity-baseline.md`、`docs/2026-12-11-plugin-health-audit.md`、`docs/harness/ACCEPTANCE-REPORT.md`、`docs/harness/components/hooks-and-gates.md`、`docs/harness/components/scripts-contracts-and-ci.md`、`docs/harness/CHANGELOG.md`。
- **原有操作方式是否发生变化？**
  无破坏性变化；以后修改 `docs/harness/components/` 下的手册不再遇到前端验证误拦，PR 云端检查覆盖更完整。

---

## [v1.1.1] - 2026-12-12 — 全流程工作流验收加固：修复技能发布门禁误拦、封堵绕过与优化新手文档

### 面向使用者的变更摘要
- **本次发生了什么变化？**
  1. **修复 `SKILL_RELEASE_GATE` 误拦非技能同步**：当你只改了 `gate_core.py`、`hooks.json` 等非技能代码时，单段 `python scripts/install_plugin.py --install --verify` 经 SHA-256 核验确认技能资产字节级零漂移后将自动放行；若改了任意技能文件、首次安装或使用重复/缩写参数与复合命令，仍严格 Fail-Closed 拦截（同步关闭 `install_plugin.py` 的 `argparse` 参数缩写）。
  2. **加固双层文档同步门禁与 Windows 兼容性**：修复 Stop 钩子调用 `checks/run.py` 在 Windows 下的 GBK 解码报错、封堵二次 Stop 早退跳过 `DOCS_GOVERNANCE` 的路径；增强 `scripts/docs_governance.py` 对中文文件名（`core.quotePath=false`）、`git mv` 重命名旧路径（`--no-renames`）、紧急例外 `deferred_docs` 覆盖范围及仅改 `registry.json` 绕过 `.md` 更新的拦截；为 `.github/workflows/docs-governance.yml` 补充只读权限声明与 `env` 传参。
  3. **落实独立 User-Advocate 文档验收改进**：在 [troubleshooting.md](troubleshooting.md) 补齐 `SKILL_RELEASE_GATE` 排查条目与 Windows PowerShell 可直接复制的 `CIRCUIT_OPEN` 重置命令；在 [tutorials.md](tutorials.md) 新增“修小 Bug（S 级）”模板并注明同步门禁边界；理顺根目录 `README.md` 与手册/交接指南中的状态口径与跳转链接。
- **为什么变化？**
  按 `eng-flow` 全流程执行独立非技术用户视角验收、双轴代码评审与影响面实证，闭环上一轮遗留问题并封堵实测发现的安全与体验隐患。
- **哪些组件受到影响？**
  - 代码与 CI：`modules/execution-gate/scripts/gate_core.py`、`scripts/install_plugin.py`、`scripts/docs_governance.py`、`.github/workflows/docs-governance.yml`、`tests/test_docs_governance.py`、`modules/execution-gate/tests/test_hard_gates_v1.py`、`modules/execution-gate/tests/test_agate.py`。
  - 手册文档：`README.md`、`docs/harness/README.md`、`docs/harness/HANDOVER.md`、`docs/harness/troubleshooting.md`、`docs/harness/tutorials.md`、`docs/harness/maintenance-and-governance.md`、`docs/harness/components/hooks-and-gates.md`、`docs/harness/components/skills-global-and-builtin.md`、`docs/harness/CHANGELOG.md`。
- **原有操作方式是否发生变化？**
  更省心：只改非技能插件资产时可直接用 `python scripts/install_plugin.py --install --verify` 同步；其他所有日常命令与门禁规则不变。

---

## [v1.1.0] - 2026-12-12 — 建立 Harness 完整知识基准与双层强制文档同步治理体系

### 面向使用者的变更摘要
- **本次发生了什么变化？**
  1. 在仓库 `docs/harness/` 下建成了完整的《Harness 使用与学习手册》，100% 盘点并逐一讲解了当前实际运行的 112 个核心组件（46 个 `eng-flow` 技能、9 个全局/Agent 技能、4 组 Hooks、5 类子代理、2 个原生编排器、6 项插件、4 份规则、5 个 MCP Servers、24 个脚本、4 份专家清单、3 条 CI 流水线）及 17 个平台内置技能边界。
  2. 新增了双层强制文档同步治理机制：
     - **第一层（Harness 内部）**：在 `modules/execution-gate/scripts/gate_core.py` 的 `Stop` 钩子中接入 `scripts/docs_governance.py`，改了工作流却没同步手册时，Agent 无法正常结束任务。
     - **第二层（GitHub 独立合并）**：新增 `.github/workflows/docs-governance.yml` 独立校验 PR 的 Git Diff 与文档一致性（启用 `main` 分支保护后作为必需检查强制锁合）。
  3. 在 `.pre-commit-config.yaml` 中同步接入本地提交前 `docs-governance` 钩子。
- **为什么变化？**
  解决系统持续演进后“不知道装载了什么、怎么用、为何这么跑、文档逐渐过时”的根因问题，让使用者真正掌控自己的 Harness，并通过机器强制门禁确保手册永远与实现同步。
- **哪些组件受到影响？**
  - 新增：`docs/harness/**` 全套知识基准与 `registry.json`、`scripts/docs_governance.py`、`.github/workflows/docs-governance.yml`、`tests/test_docs_governance.py`。
  - 更新：`modules/execution-gate/scripts/gate_core.py`（`Stop` 钩子新增文档治理强拦截）、`.pre-commit-config.yaml`、根目录 `README.md`。
- **原有操作方式是否发生变化？**
  - 日常使用现有技能和开发代码的方式**完全不变**。
  - **新增硬要求**：以后凡是修改工作流/技能/钩子/脚本/CI，在任务结束前和提 PR 合并前，必须同步增量更新受影响的手册与本 `CHANGELOG.md`（若为允许豁免的纯内部改动，需在 `docs/harness/doc-impact.json` 写明具体依据）。
- **哪些旧知识依然有效？**
  `eng-flow` S/M/L 分档路由、`execution-gate` 原有全部安全/测试/熔断规则、`ponytail` 精简模式、`install_plugin.py` 零漂移同步流程均完全有效。
- **使用者是否需要学习新内容？**
  建议花 5 分钟先读 [使用者交接指南 HANDOVER.md](HANDOVER.md)，了解手册入口和 2 条一键体检命令即可。
- **是否存在已知限制？**
  详见 [项目验收报告 ACCEPTANCE-REPORT.md](ACCEPTANCE-REPORT.md) 的“客观限制与未完成项”章节。
- **相关说明书位置**：
  [主手册入口 README.md](README.md) · [组件清单 component-inventory.md](component-inventory.md) · [维护与治理指南 maintenance-and-governance.md](maintenance-and-governance.md)

---

## [v1.0.0] - 2026-12-11 — `eng-flow` v1.0 全量内化落地（历史基线）

### 面向使用者的变更摘要
- **本次发生了什么变化？**：完成 `eng-flow` v1.0 单仓整合（合并工作流核心、构建验证、技能工程、精选工具、Ponytail、Execution Gate 与 2 个原生 `run_workflow` 编排器），建立 `layer_rules.toml` 分层边界、`scripts/install_plugin.py` 零漂移安装器与对抗契约测试。
- **历史基线档案**：见 `docs/specs/2026-12-11-eng-flow-v1-architecture-spec.md` 与 `docs/adr/`。
