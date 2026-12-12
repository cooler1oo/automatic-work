# 组件百科：Agents、Subagents 与原生编排器（7 个）

> 当一个任务需要并行处理、保持独立视角（防止主对话偏见）或操作浏览器时，主 Agent 不会一个人硬扛，而是通过 **Subagents（子代理）** 或 **`run_workflow` 原生编排器** 协同完成。

---

## 一、运行时子代理（5 类）

### 1. `self`（全能通用子代理）
- **是什么**：继承主 Agent 全部工具、系统提示词和模型的独立对话分身（通过 `invoke_subagent(TypeName="self")` 启动）。
- **通俗解释**：克隆一个和你一模一样的助手，派去独立完成一个子任务（比如在 `workspace="branch"` 隔离分支里并行改代码），干完后发消息汇报结果。
- **使用边界**：适合单工单独立实施；若要扇出很多并行子任务，应改用 `run_workflow`。

### 2. `research`（只读调研子代理）
- **是什么**：只具备文件读取、代码检索和网络搜索能力的只读分身（无写权限、无本地网络旁路）。
- **通俗解释**：派去“只看不改”的资料员，专门负责翻大量文件或文档并带回精炼结论，防止几十次搜索把主对话的记忆窗口撑爆。
- **使用边界**：简单一两步查询主 Agent 自己做更快；大范围代码库普查时委派给它。

### 3. `browser`（内置浏览器子代理）
- **是什么**：操作 Antigravity 内置 WebView 浏览器的专用子代理（点击、填表、滚动、截图、检查页面状态），无 Shell 权限，文件访问仅限自身沙盒目录。
- **通俗解释**：替你打开真实网页看界面、点按钮、验收前端效果的操作员。
- **关键安全与协作规则**：
  - 访问外部网站或付款页面被拦截时会暂停并报告，绝不绕过验证码（CAPTCHA）或防机器人挑战。
  - 若需要登录或确认偏好，会暂停询问使用者，得到答复后在同一标签页继续执行。
  - 每次执行后宿主会发送受信任的 `BROWSER_HOST_FACTS` 记录核验其真实访问过的站点与截图。

### 4. `image-generator`（图像生成/编辑子代理）
- **是什么**：根据设计简报生成或编辑图片并返回保存路径的专用子代理。
- **适用场景**：需要生成 UI 原型图、配图、视觉素材时调用。

### 5. `user-advocate`（用户代言人角色子代理）
- **是什么**：定义在 `modules/workflow-core/skills/eng-flow/SKILL.md` 宪章中的关键治理角色，在 M/L 级任务的**方案冻结前**和**交付验收前**以全新空上下文启动。
- **通俗解释**：专门代表“不懂代码但很在意好不好用的普通用户”来挑刺的质检员——它不看冗长代码细节，只看目标、方案和最终面向用户的输出，专门否决工程师自嗨式的复杂设计。
- **自主权与红线**：有权直接决定默认配置、报错提示是否易懂、防呆设计；但若涉及改变产品核心定位、砍掉用户要的功能、引入破坏性变更或额外费用，必须升级给真实用户拍板。

---

## 二、原生 `run_workflow` 编排器（`workflows/`，2 个）

Antigravity 原生 `run_workflow` 工具允许用 Python 脚本确定性地编排多个智能体（`phase` / `parallel` / `pipeline` / `agent`），且要求每个智能体必须返回符合 JSON Schema 的结构化结果。本仓库目前落地了 2 个经过完整单测验证的原生编排器：

### 6. `code_review_workflow.py`（双轴代码评审编排器）
- **真实路径**：`workflows/code_review_workflow.py`（测试：`tests/test_workflows.py`）。状态：`enabled-active`（`runtime-verified`）。
- **核心作用**：把 `code-review` 技能的“双轴并行评审”固化为确定性 Python 编排：
  1. 并行启动两个只读子代理：
     - **Standards 轴**：基于 `fixed_point`（基准提交/分支）审查代码规范与坏味道，并**自动挂载 `contracts/checklists/security.md` 安全检查清单**。
     - **Spec 轴**：对照规格说明书核查需求遗漏与行为漂移。
  2. 对两个轴的发现按 `P0 > P1 > P2` 排序、去重汇总。
  3. 使用 `contracts/schemas/code-review-report.schema.json` 做强 Schema 校验——存在任何 `P0` 或 `P1` 发现时判定为阻断（blocking）。
- **分层约束**：遵守 `layer_rules.toml`，只读取 `contracts/`，绝不反向导入 `modules/` 或 `scripts/`。

### 7. `skill_eval_workflow.py`（技能工程 P4~P7 评测发布编排器）
- **真实路径**：`workflows/skill_eval_workflow.py`（测试：`tests/test_workflows.py`）。状态：`enabled-active`（`runtime-verified`）。
- **核心作用**：串联技能工程的静态校验、独立评审、双盲 A/B 实证评测与最终质量门禁：
  - **P4**：子进程调用 `validate_skill.py` + 独立 Reviewer 子代理按 Rubric 打分 + `score_review.py` 计算加权分。
  - **P5**：隔离运行无技能 vs 有技能 A/B 任务 + `adapt_comparator.py` 解盲 + `aggregate_benchmark.py` 汇总统计。
  - **P7**：调用 `evaluate_quality_gates.py` 做 Fail-Closed 发布判定，输出强校验符合 `contracts/schemas/skill-eval-pipeline.schema.json` 的报告供 `execution-gate` 消费。
- **分层约束**：仅通过 `subprocess` 调用 `modules/skill-engineering/scripts/` 脚本，保持与 `modules/` 源码解耦。
