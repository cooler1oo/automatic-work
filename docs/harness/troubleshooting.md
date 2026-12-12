# 故障排查指南

> 当你遇到“被拦住了”“命令跑不通”“文档检查红灯”或“改了配置没生效”时，直接按下面的现象对照排查。每一条都给出**判断依据**和**安全恢复方式**。

---

## 一、被 `execution-gate` 硬闸门拦截

| 报错关键词 / 现象 | 真正原因 | 安全解决方法 |
|---|---|---|
| `PROTECT_MAIN`：当前处于受保护主分支，禁止直接修改代码 | 你或 Agent 当前停留在 `main` 分支上试图改代码文件（纯文档改动豁免）。 | 先切出特性分支：`git checkout -b feat/your-task`，再修改代码。 |
| `INV`：改代码前必须先调查目标文件/目录 | Agent 没读过目标文件就直接试图编辑它。 | 先用 `read_file` 或搜索工具查看目标文件，再执行修改。 |
| `CIRCUIT_OPEN`：同一验证命令已连续失败 2 次触发熔断 | 连续修补两次都没过同一个测试，系统强制止损防止越改越乱。 | **推荐**：先停下来排查底层根因并换思路，或重开新会话（状态自动清零）。若确需在当前会话手动重置，在 Windows PowerShell 运行（通过 stdin 传入 JSON）：<br>`'{"session_id":"<会话ID>","reason":"已确认根因并修复前提"}' \| python modules/execution-gate/scripts/agate.py reset-circuit` |
| `SKILL_RELEASE_GATE`：技能发布质量门禁未通过 | 你或 Agent 改动了 `modules/*/skills/**` 下的技能文件（或首次安装到空插件目录），但尚未产出通过的 `quality_gates_report.json` 报告。 | ① 若确实修改了技能：走 `/skill-engineering` 跑完 `evaluate_quality_gates.py` 拿到 PASS 报告后再由 Agent 同步；<br>② 若**只修改了非技能资产**（如 `gate_core.py`、`hooks.json`、`workflows/`），当前门禁在检测到技能资产字节级零漂移时已自动放行单段 `python scripts/install_plugin.py --install --verify`；<br>③ 也可由使用者本人在本地终端核对后手动执行同步。 |
| `[STOP GATE] CODE CHANGED ... NO VERIFICATION COMMAND RAN` | 改了代码但没跑过真实测试，或者项目有测试套件但只跑了 `ruff` 静态检查。 | 运行真实测试（如 `python -m pytest tests/ -m "not slow" -q`），跑通后即可正常结束。 |
| `[STOP GATE][DOCS_GOVERNANCE]` 文档同步门禁阻断 | 改了工作流/钩子/脚本/CI，但没同步更新对应手册或 `CHANGELOG.md`，或存在断链/敏感路径。 | 运行 `python scripts/docs_governance.py --check-all --mode working-tree` 看具体缺失项，逐项补齐后再结束。 |
| `R1`~`R7` / `PROTECTED_PATH` | 命令触及 Antigravity/WorkBuddy 安装目录、杀客户端进程或盘根删除。 | 这是安全红线保护，绝对不要绕过；核对目标路径是否写错，确需重启客户端请由你手动关闭重启。 |

---

## 二、文档同步治理门禁（`docs_governance.py` / GitHub CI）失败

| 报错类别 | 含义解释 | 如何修复 |
|---|---|---|
| **资产不一致 (`UNREGISTERED_COMPONENT` / `STALE_COMPONENT`)** | 仓库里新增或删除了 Skill / Workflow / CI / Script，但 `docs/harness/registry.json` 没同步。 | 更新 `docs/harness/registry.json`、`docs/harness/component-inventory.md` 及对应组件百科。 |
| **工作流变更未同步文档 (`MISSING_DOC_UPDATE`)** | 改动命中了 `impact_rules`，但对应的目标文档或 `docs/harness/CHANGELOG.md` 没一起更新。 | 按报错提示只增量更新受影响的 1~2 份文档和 `CHANGELOG.md` 的用户变更摘要。 |
| **纯内部变更理由不合格 (`INVALID_INTERNAL_DECLARATION`)** | 改了允许豁免的内部代码（如内部脚本重构），但未提供 `docs/harness/doc-impact.json`，或理由太短（<15 字）/含“无需更新文档”等敷衍词。 | 在 `docs/harness/doc-impact.json` 写明 `classification: "internal-only"`、具体变更原因和验证证据。*(注：改了 `SKILL.md` / `hooks.json` / `plugin.json` 不允许用纯内部理由绕过。)* |
| **未知路径改动 (`UNKNOWN_IMPACT_PATH`)** | 改了 `registry.json` 里既没归类到影响规则、也没归类到非影响前缀的新路径（Fail-Closed 阻断）。 | 在 `docs/harness/registry.json` 中为该路径补充明确的 `impact_rules` 或 `non_user_impact_prefixes`。 |
| **失效链接 (`BROKEN_LINK`)** | `docs/harness/` 下的 Markdown 链接指向了不存在的文件。 | 修正相对路径或补齐目标文件。 |
| **敏感信息拦截 (`SENSITIVE_LEAK`)** | 文档中不小心混入了本机绝对路径（如 `C:\Users\...`、`d:\...`）或 Token 格式。 | 立刻替换为 `~` / `%USERPROFILE%` / 仓库相对路径，绝不提交真实凭据。 |

---

## 三、本机环境、插件同步与测试常见故障

1. **改了仓库里的插件/技能/钩子，但 Antigravity 行为没变化**
   - **诊断**：运行 `python scripts/install_plugin.py --verify`，若输出 `DRIFT_DETECTED` 说明仓库和本机插件目录不同步。
   - **恢复**：运行 `python scripts/install_plugin.py --install --verify`，确认 `[VERIFY OK]`；若改了 `hooks.json` 或 `plugin.json`，重启 Antigravity 生效。
2. **Windows 下运行 `agy-dart_fast` 的 `run_checks` 报错“系统找不到指定的路径”或 `;` 语法错**
   - **原因**：`run_checks` 在 Windows 默认通过 `cmd.exe` 执行，不认 bash 的 `ls`、`;` 或 `|| true`。
   - **恢复**：改用跨平台 `python -c ...` 或改用 `run_command`（PowerShell）。
3. **PR 上跑 `related_tests.py` 显示选出 0 个测试**
   - **排查**：确认你改动的是否是纯文档（纯文档确实不跑 Python 单测）；如果改了 `.py` 却选出 0 个测试，检查 `scripts/related_tests.py` 中的 `.as_posix()` 是否被误改。
4. **GitHub PR 提示 `docs-governance` 检查失败无法合并**
   - **原因**：第二层独立合并闸门生效拦截。点击 GitHub PR 页该检查的 **Details** 查看具体哪一项规则未通过，在本地分支修复并 push 新提交，检查变绿后即可合并。
5. **不知道文档和当前系统到底有没有不同步**
   - **一键体检命令**：
     ```powershell
     python scripts/install_plugin.py --verify
     python scripts/docs_governance.py --check-all --mode working-tree
     ```
     两条全绿 = 仓库与本机插件零漂移 + 知识手册与仓库实现 100% 同步。
