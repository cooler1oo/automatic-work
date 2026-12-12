# 组件百科：脚本、契约与 GitHub CI 流水线（31 个）

> 本页汇总仓库中所有确定性执行的 **24 个脚本**、**4 份专家检查清单 + 12 个 JSON Schema 契约** 以及 **3 条 GitHub Actions CI 流水线**。

---

## 一、仓库根目录运维与治理脚本（`scripts/`，4 个）

| 脚本路径 | 职责与用途 | 常用运行命令 | 验证状态 |
|---|---|---|---|
| `scripts/install_plugin.py` | **零漂移插件同步与 SHA-256 校验器**：把仓库中的 `plugin.json`、`hooks.json`、`contracts/`、`modules/`、`workflows/` 同步到 `~/.gemini/config/plugins/eng-flow/`，并逐文件校验哈希一致。 | `python scripts/install_plugin.py --install --verify` | `runtime-verified` |
| `scripts/docs_governance.py` | **【新增】双层文档同步治理核心引擎**：执行资产双向一致性检查、失效链接扫描、公开仓库敏感信息防泄漏检查、Git Diff 影响面分析、纯内部变更依据校验与受控紧急例外审计。 | `python scripts/docs_governance.py --check-all --mode working-tree` | `runtime-verified` |
| `scripts/related_tests.py` | **PR 相关快测试选择器**：基于 `git diff` 与 Python AST 导入图，仅挑选受本次改动影响的快测试（跳过 `@pytest.mark.slow`）；**必须保留 `.as_posix()` 以防 Windows 反斜杠失配漏跑测试**。 | `python scripts/related_tests.py origin/main` | `static-verified` |
| `scripts/check_upstream.py` | **上游仓库只读追踪器**：离线校验 `upstream-manifest.json` 结构，在线只读对比上游 `mattpocock-skills` 与 `ponytail` 是否有新提交（绝不自动覆盖本地适配）。 | `python scripts/check_upstream.py --offline` | `static-verified` |

---

## 二、项目级检查工具集（`tools/`，6 个核心脚本）

由 `project-checks`（`modules/execution-gate/checks/run.py`）安装并由 `.pre-commit-config.yaml` 调用：

- `tools/eng_checks/__main__.py`：统一命令行入口（支持 `--arch` / `--ts-guard` / `--staged` / `--commit-msg` / `--pre-push`）。
- `tools/eng_checks/arch.py`：读取 `layer_rules.toml`，跨 Python/TS/JS 检查模块单向依赖与禁止直连驱动。
- `tools/eng_checks/git_rules.py`：检查提交大小、提交信息规范（含验证说明）和推送前工作区干净度。
- `tools/eng_checks/ts_guard.py`：零依赖 TS/JS 双轨守卫（防密钥泄漏、`.env` 提交、类型逃逸与吞错）。
- `tools/doc_checks/__main__.py` & `tools/doc_checks/reuse.py`：检查 `docs/tech|prd|specs|research/` 设计文档是否包含合法的「复用调研」对照表（防止重复造轮子）。

---

## 三、模块内部脚本（`modules/*/scripts/`，14 个）

### 1. `execution-gate` 运行时（3 个）
- `modules/execution-gate/scripts/agate.py`：Antigravity 协议适配器（双向转换载荷与 `decision` 字段）。
- `modules/execution-gate/scripts/gate_core.py`：核心规则引擎（高危命令、受保护路径、先查后改、主分支保护、2 次熔断、测试验证状态机、文档治理 Stop 拦截）。
- `modules/execution-gate/checks/run.py`：项目级质量闸安装器与 `--status` 巡检器。

### 2. `ponytail` 运行时（4 个 Node.js 脚本）
- `modules/ponytail/scripts/antigravity-hook.js`：Antigravity `SessionStart` / `PreInvocation` 钩子入口。
- `modules/ponytail/scripts/ponytail-config.js`：解析档位优先级（环境变量 > 配置文件 > 默认 `full`）。
- `modules/ponytail/scripts/ponytail-instructions.js`：按档位生成精简指令文本。
- `modules/ponytail/scripts/ponytail-runtime.js`：运行时状态读写辅助模块。

### 3. `skill-engineering` 评测与打包工具链（7 个 Python 脚本）
- `validate_skill.py`：静态校验 `SKILL.md` 格式、frontmatter 与命名规范。
- `score_review.py`：结合静态验证分（权重 0.2）与独立评审分计算 Rubric 总分。
- `adapt_comparator.py`：对双盲对比结果安全解盲，生成规范评测记录。
- `aggregate_benchmark.py`：汇总多轮 Grader 与 Comparator 统计基准。
- `evaluate_quality_gates.py`：Fail-Closed 技能发布质量门禁判定器。
- `check_dependencies.py`：校验 `contracts/external-dependencies.json` 声明的外部技能依赖状态。
- `package_skill.py`：将技能目录打包为可分发的 `.skill` 包。

*(另注：技能内附带的 2 个 Shell 模板 `diagnosing-bugs/scripts/hitl-loop.template.sh` 与 `wizard/template.sh` 属于供用户复制定制的参考模板，不直接作为仓库运行时脚本执行。)*

---

## 四、共享契约层（`contracts/`，17 个文件）

### 1. 专家检查清单（`contracts/checklists/`，4 份）
- `security.md`：安全基线清单，由 `workflows/code_review_workflow.py` 在 Standards 评审轴自动挂载。
- `documentation.md`：文档与 ADR 规范清单，改动公共接口或架构时由 `eng-flow` 查阅。
- `performance.md`：性能敏感路径检查清单，设计阶段查阅。
- `ci-cd.md`：流水线与发布门禁检查清单，修改 CI 或发布配置时查阅。

### 2. 数据契约与 JSON Schemas（`contracts/schemas/`，12 份 + 外部依赖清单 1 份）
- 工程评审契约：`code-review-report.schema.json`。
- 技能工程评测契约（11 份）：`skill-eval-pipeline.schema.json`、`benchmark.schema.json`、`blind-mapping.schema.json`、`canonical-record.schema.json`、`comparison.schema.json`、`config.schema.json`、`criterion.schema.json`、`evals.schema.json`、`grading.schema.json`、`quality-gates.schema.json`、`rubric.schema.json`。
- 外部依赖契约：`contracts/external-dependencies.json`（显式声明 `research`、`setup-matt-pocock-skills`、`grill-me` 的来源与缺失降级策略）。

---

## 五、GitHub Actions 云端 CI 流水线（`.github/workflows/`，3 条）

| 流水线文件 | 工作流名称 | 触发时机 | 执行内容与作用 |
|---|---|---|---|
| `.github/workflows/pr-fast.yml` | `PR 快检查`（Job: `fast`） | Pull Request | 限时 5 分钟：跑 `ruff check .`、`ruff format --check .`、`mypy`（覆盖 `app`/`tests`/`scripts`/`workflows`/`tools`）、`python -m tools.eng_checks --arch`、`python -m tools.doc_checks --changed` + `scripts/related_tests.py`（仅跑受改动影响的快测试）。 |
| `.github/workflows/docs-governance.yml` | `文档同步治理门禁`（Job: `docs-governance`） | Pull Request & Push to `main` | **【第二层独立合并闸门】**：独立运行 `scripts/docs_governance.py --check-all --mode pr --base origin/<base>`，校验资产一致性、链接、敏感信息防泄漏、工作流改动增量文档同步与变更摘要。**配置为 `main` 分支 Required Status Check，失败即阻止合并。** |
| `.github/workflows/main-full.yml` | `主分支全量测试`（Job: `full`） | Push to `main` | 合入 `main` 后跑全量 `pytest`（包含 `@pytest.mark.slow` 慢测试），作为发布基线。 |
