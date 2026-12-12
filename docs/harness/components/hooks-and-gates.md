# 组件百科：Hooks 与强制硬闸门（4 组）

> **核心概念**：在当前 Harness 中，**Rules（规则）是“软规范”**（靠 AI 读了之后自觉遵守），而 **Hooks（钩子）和 Git/CI 检查是“硬闸门”**——由程序脚本和退出码确定性拦截，哪怕大模型忘了规则也绝对绕不过去。

---

## 1. `execution-gate`（第一层全局会话执行硬闸门）

- **基本认知**：挂载在 `hooks.json` 中，执行入口为 `modules/execution-gate/scripts/agate.py`，核心规则引擎为 `modules/execution-gate/scripts/gate_core.py`（纯 Python 标准库，零外部依赖）。状态：`enabled-active`（`runtime-verified`）。
- **通俗解释**：装在 AI 操作台上的“全自动安检门 + 出厂质检闸机”。工具还没执行前先安检，执行完登记台账，任务想结束时必须刷“测试通过 + 文档同步通过”两张通行证，缺一张就原地拦下。
- **挂载生命周期事件**：
  - `SessionStart` → `agate.py session`：清理旧会话状态、定期清理过期日志、写入存活心跳。
  - `PreToolUse(*)` → `agate.py pre`：对所有工具（含原生工具与 `agy-dart_fast` MCP 批量工具）统一安检，违规直接输出 `{"decision": "deny", "reason": "..."}`。
  - `PostToolUse(*)` → `agate.py post`：解析工具输出和退出码（识别 `exit_code != 0`、`Command exited with code N`、`[FAIL]`），更新已调查文件、已修改文件、测试验证状态机与 2 次失败熔断计数。
  - `Stop` → `agate.py stop`：任务结束前总检，不通过时 `gate_core.py` 以退出码 `2` 退出，`agate.py` 翻译为 `{"decision": "continue", "reason": "..."}`，强制阻断 Agent 结束。
- **已验证核心拦截规则清单（源码位置：`gate_core.py` `DENY_REASON` 与 `cmd_stop`）**：
  1. **高危命令拦截（`R1`~`R7` / `R7-ENC`）**：禁止改写 Antigravity/WorkBuddy 安装目录、禁止强杀客户端进程、禁止清盘根/系统目录/家目录、禁止无法解码的 PowerShell 编码命令。
  2. **受保护路径拦截（`PROTECTED_PATH`）**：Windows 路径归一化后禁止写入系统目录或客户端安装树。
  3. **先查后改（`INV`）**：改已有代码前必须先读过或搜到过目标文件。
  4. **主分支保护（`PROTECT_MAIN`）**：当前处于 `main`/`master` 分支时禁止直接修改代码文件（纯文档改动豁免）。
  5. **2 次连续失败熔断（`CIRCUIT_OPEN`）**：同一验证命令连续失败 2 次后禁止盲目继续改代码，强制停下检验底层前提（可通过 `agate.py reset-circuit` 重置）。
  6. **技能发布门禁（`SKILL_RELEASE_GATE`）**：当检测到技能资产（`modules/*/skills/**`）存在新增、删除或字节级漂移、首次安装到空插件目录、复合命令/参数歧义或运行 `package_skill.py` 时，质量门禁未通过即 Fail-Closed 拦截；若单段 `install_plugin.py --install` 经 SHA-256 核验技能资产零漂移（纯非技能代码同步），则精准放行。
  7. **改完必验状态机（`Stop` 拦截）**：改了代码必须跑真实测试（项目有测试集时仅跑 lint 不算通过）；改了前端代码（后缀为 `.html/.css/.jsx/.tsx/.vue` 等，或位于前端目录下的源码文件，排除 `.md` 等纯文档）需经浏览器验证。
  8. **项目规则完整性检查（`Stop` 拦截）**：已签字仓库若删除了 `project-checks` 规则会被拦。
  9. **【新增】第一层文档同步验收闸门（`DOCS_GOVERNANCE`，`Stop` 拦截）**：在配置了 `docs/harness/registry.json` 与 `scripts/docs_governance.py` 的仓库中，如果工作区存在未同步文档的工作流改动、失效链接、未归类文件或敏感信息泄露，`Stop` 钩子直接 `sys.exit(2)` 强拦截，不允许 Agent 正常结束任务（即使二次 Stop 释放了普通未验证提醒，文档同步门禁依然不可跳过）！
- **限制与维护**：`agate.py` 对自身内部异常保持 `fail-open`（防止脚本损坏导致整个对话死锁），但对业务规则判定（尤其是 `DOCS_GOVERNANCE`、`R7-ENC`、`SKILL_RELEASE_GATE`）严格 `fail-closed`。修改后必须运行 `python scripts/install_plugin.py --install --verify` 同步到本机 `~/.gemini/config/plugins/eng-flow/`。

---

## 2. `ponytail-mode`（精简约束动态注入钩子）

- **基本认知**：挂载在 `hooks.json`，执行入口 `node modules/ponytail/scripts/antigravity-hook.js`。状态：`enabled-active`（`runtime-verified`）。
- **挂载事件**：`SessionStart` 与 `PreInvocation`。
- **作用机制**：读取当前 `ponytail` 档位配置（环境变量 `PONYTAIL_DEFAULT_MODE` > 配置文件 `%APPDATA%\ponytail\config.json` > 默认 `full`），动态把最小改动约束与末尾风险汇报要求注入上下文；不阻断工具执行。
- **使用方式**：平时无需手动管理；输入 `/ponytail lite|full|ultra|off` 即可切换档位。

---

## 3. `agy-dart-lifecycle`（上下文与输出过滤看门狗）

- **基本认知**：位于本机 `~/.gemini/config/plugins/agy-dart/hooks.json`（插件版本 `1.21.19`）。状态：`enabled-active`（`runtime-verified`）。
- **挂载事件**：`SessionStart`、`PreToolUse(run_command|read_file|view_file)`、`PostToolUse`、`PreInvocation`、`Stop`。
- **作用机制**：在会话启动时注入项目结构与 Git 快照（即每轮对话开头的 `[agy-dart startup snapshot]`），对超长命令行输出进行压缩过滤以节省上下文窗口，并维护 Sidecar 仪表盘状态。设计为非阻塞型（异常时放行）。

---

## 4. `pre-commit-git-hooks`（项目级本地 Git 钩子）

- **基本认知**：定义在仓库根目录 `.pre-commit-config.yaml`，全部采用 `repo: local` 本地执行（不依赖外网拉取）。状态：`enabled-active`（`runtime-verified`）。
- **包含的真实检查项**：
  1. `ruff-check` & `ruff-format`（`pre-commit`）：Python 代码静态检查与自动格式化。
  2. `arch-boundaries`（`pre-commit`）：调用 `python -B -m tools.eng_checks --arch`，按 `layer_rules.toml` 校验跨模块分层边界。
  3. `ts-universal-guard`（`pre-commit`）：调用 `python -B -m tools.eng_checks --ts-guard`，检查 JS/TS 密钥泄漏与 `.env` 误提交。
  4. `commit-size`（`pre-commit`）：限制单次提交体积过大。
  5. `doc-checks`（`pre-commit`）：对 `docs/tech|prd|specs|research/` 检查复用调研表。
  6. `docs-governance`（`pre-commit`，**新增**）：调用 `python scripts/docs_governance.py --check-all --mode staged`，在提交前拦住未同步手册或损坏链接的改动。
  7. `commit-message`（`commit-msg`）：校验提交信息格式、正文与验证记录。
  8. `prepush-clean`（`pre-push`）：推送前确保工作区干净。
- **注意**：本地 Git 钩子只是辅助防线；即便有人用 `--no-verify` 跳过它，仍会被**第一层 `execution-gate` Stop 钩子**和**第二层 GitHub 独立合并闸门**拦住。
