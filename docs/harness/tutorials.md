# 实战操作教程（端到端演练）

> 本页提供 4 套最常用核心工作流的**端到端实战教程**。所有命令、路径和提示词模板均已对照本仓库真实环境核查，可直接复制使用。

---

## 实战 1：发起一次标准工程改动并安全合并（`eng-flow` M 级全流程）

### 1. 任务场景
你想给 `scripts/check_upstream.py` 增加一个新的命令行选项（例如输出 JSON 摘要），或者修改某个现有技能的规则。

### 2. 你怎么向 Agent 描述需求（可复制模板）
```text
我想给 <目标文件/模块> 增加 <具体功能>，用来解决 <具体痛点>。
请按 eng-flow 流程推进：先帮我确认需求和改动范围，在独立分支上实现并补齐测试，完成后同步更新相关手册，最后给我看实证结果，合并前停下来等我确认。
```

### 3. 系统内部会发生什么（你可以观察到的迹象）
1. **自动切分支**：因为 `execution-gate` 有 `PROTECT_MAIN` 规则，Agent 不会直接在 `main` 上改代码，会先切出一个新分支（如 `feat/xxx`）。
2. **先查后改**：Agent 会先读取目标文件和现有测试（否则会触发 `INV` 拦截）。
3. **测试驱动与验证**：改完代码后运行 `ruff check .`、`ruff format --check .`、`mypy`、`pytest`。
4. **文档同步**：因为动了 `scripts/`，Agent 会自动增量更新 `docs/harness/components/scripts-contracts-and-ci.md` 和 `docs/harness/CHANGELOG.md`。
5. **Stop 闸门放行**：所有测试和 `scripts/docs_governance.py` 通过后，Agent 才会正式向你汇报结果。

### 4. 你如何验收结果
在终端（仓库根目录）可以自己跑下面两条命令独立核验：
```powershell
python scripts/docs_governance.py --check-all --mode working-tree
python -m pytest tests/ -m "not slow" -q
```
两条命令都返回退出码 `0`（无错误提示），说明本地测试与文档同步均已合格。

---

## 实战 2：修改仓库插件后，同步到本机让 Antigravity 真正生效

### 1. 任务场景
你在仓库里修改了某个 `SKILL.md`、`hooks.json` 或 `gate_core.py`，想让本机正在用的 Antigravity 立即加载最新版本。

### 2. 操作命令（可复制）
```powershell
python scripts/install_plugin.py --install --verify
```

### 3. 预期成功输出（已实证格式）
```text
[INSTALL] synced 144 files (copied=..., unchanged=..., removed=0) -> ...\eng-flow
[VERIFY OK] 144 files match SHA-256 exactly.
```
> **提示**：
> - 如果你只改了 `docs/` 下的手册，不需要运行同步脚本，因为 `install_plugin.py` 只同步运行时插件资产（`plugin.json`、`hooks.json`、`contracts/`、`modules/`、`workflows/`）。
> - **门禁边界**：如果本次**只改了非技能资产**（如 `gate_core.py`、`hooks.json`、`workflows/`），`execution-gate` 校验到技能资产字节级零漂移会自动放行单段 `python scripts/install_plugin.py --install --verify`；如果改动了 `modules/*/skills/**` 下的 `SKILL.md`，则必须先过 `SKILL_RELEASE_GATE`（运行 `/skill-engineering` 拿到 PASS 报告）或由使用者本人在本地终端手动同步。

---

## 实战 3：体验并验证“增量文档同步”与双层门禁

### 1. 场景：改了一个技能，但不确定该更新哪几本手册
只需运行文档影响分析命令，系统会精确告诉你受影响的文档清单（无需猜、更不需要重写整本手册）：
```powershell
python scripts/docs_governance.py --check-diff --mode working-tree
```

### 2. 预期观察
- **如果你改了 `modules/workflow-core/skills/reframe/SKILL.md` 但还没改文档**：
  命令会返回非 0 退出码（阻断），并明确提示：
  `受影响必须增量更新的文档：docs/harness/components/skills-workflow-core.md（或 component-inventory.md / registry.json）及 docs/harness/CHANGELOG.md`。
- **当你只增量更新了对应组件小节和 `CHANGELOG.md` 后再跑**：
  命令返回 `[PASS]`（退出码 0），其余未受影响的手册章节完全原样保留。

---

## 实战 4：创建或优化一个新的 Agent Skill（`skill-engineering` 独立线）

### 1. 你怎么向 Agent 描述需求（可复制模板）
```text
我经常需要重复做 <某件具体事情，例如：整理会议纪要并输出固定三段格式>。
请按 skill-engineering 流程帮我创建一个新的 Agent Skill：先测无技能基线，再起草 SKILL.md，并用独立审计和 A/B 评测验证确实变好后再告诉我是否达标。
```

### 2. 系统协作与验收
1. `skill-creator` 负责建立基线并起草技能。
2. `skill-optimizer`（通过 `workflows/skill_eval_workflow.py`）以独立视角跑 `validate_skill.py`、`score_review.py` 与双盲 A/B 评测。
3. 只有 `evaluate_quality_gates.py` 给出 PASS，才允许通过 `execution-gate` 的 `SKILL_RELEASE_GATE` 发布；如果新增到了本仓库 `modules/`，还必须同步登记进 `docs/harness/registry.json` 与对应百科。

---

## 实战 5：快速排查并修复一个小 Bug（`eng-flow` S 级 / `/diagnosing-bugs`）

### 1. 你怎么向 Agent 描述需求（可复制模板）
```text
我运行 <具体命令/操作> 时遇到报错：<粘贴报错原文>。
请按 /diagnosing-bugs 先定位根因并用一个小测试稳定复现（红灯），再用最小改动修好（绿灯），最后跑完相关测试和文档同步检查告诉我结果。
```

### 2. 预期观察
- Agent 会先查相关代码（满足 `INV`），写一个复现失败的测试，再做最小改动修好并跑通全套检查；如果只改了 1~3 个文件且不改公开接口，直接走 S 级快闭环，不会过度设计。
