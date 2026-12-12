# 工作流场景指南与双向索引

> 本页从**你手头遇到的真实任务**出发，告诉你“应该选哪条路、需要主动说什么、后台哪些组件会自动介入、最终怎么验收”。

---

## 一、常见任务场景决策总表

| 你面临的真实任务 | 推荐工作流 / 入口 | 你需要主动做什么 | 自动介入的后台组件 | 预期产物与验收标准 |
|---|---|---|---|---|
| **1. 小修小补（<=3 文件，不改公共接口）** | `eng-flow` **S 级** | 讲清现象或期望行为即可 | `in-your-own-words` → `tdd`/`diagnosing-bugs` → `blast-radius` → `execution-gate` | 有新增/通过的测试，改动范围精准，Stop 闸门放行 |
| **2. 新功能或中等改动（单分支可完成）** | `eng-flow` **M 级** | 回答 `grill-with-docs` 的产品问题，最后审批 PR | `architect` → `User-Advocate` → `implement` → `code-review` (`code_review_workflow.py`) → `pr` | 方案对齐、测试全绿、无 P0/P1 评审问题、PR 含实证 |
| **3. 跨模块大型改造 / 范围模糊** | `eng-flow` **L 级** | 参与前期 `wayfinder`/`grill-with-docs` 拍板，按阶段交接 | `to-spec` → `to-tickets` → `implement-spec` → `handoff` → `code-review` → `retro` | 规格书 + 工单 DAG + 分支实测报告 + 复盘沉淀 |
| **4. 报错、功能坏了、变慢查原因** | `/diagnosing-bugs` | 贴出报错原文或复现步骤 | `execution-gate`（2 次失败熔断）+ `tdd` 回归测试 | 先定位根因并复现，再修代码并补回归测试 |
| **5. 新建或优化一个 Agent Skill** | `/skill-engineering`（或 `/skill-creator` / `/skill-optimizer`） | 提出想沉淀的流程和触发期望 | `skill_eval_workflow.py` + 7 个评分/门禁脚本 + `execution-gate` (`SKILL_RELEASE_GATE`) | 静态校验、独立 Rubric 评审与双盲 A/B 达标后才发布 |
| **6. 给现有工作流做修改并保持手册同步** | `eng-flow` + 双层文档治理 | 在特性分支改工作流，同步增量更新受影响手册与 `CHANGELOG.md` | `scripts/docs_governance.py` + `execution-gate` Stop 闸门 + GitHub `docs-governance.yml` | 本地 Stop 闸门通过 + GitHub PR `docs-governance` 绿灯 |
| **7. 觉得 AI 写的代码太啰嗦或想查技术债** | `/ponytail ultra` / `/ponytail-review` / `/ponytail-debt` | 显式输入斜杠命令 | `ponytail-mode` Hook 动态切换档位 | 输出冗余项或 `shortcut:` 技术债账单 |
| **8. 听不懂 AI 正在做什么专业操作** | `/wait-what` | 直接发送 `/wait-what` | 无写操作，立刻切换大白话解释模式 | 清晰解释当前步骤、原因与影响 |
| **9. 查某个技术方案或官方文档** | `/research` | 说明想查的问题 | `research` 只读子代理（不污染主对话） | 生成带一手来源引用的 Markdown 调研结论 |
| **10. 给另一个新项目装本地质量闸** | `/project-checks` | 明确说“给这个项目装 checks” | `modules/execution-gate/checks/run.py --install` | 生成 `.pre-commit-config.yaml` / `layer_rules.toml` 且 `--status` 全绿 |

---

## 二、为什么这么选？以及替代方案

- **为什么普通开发用 `eng-flow`，而造技能必须用 `skill-engineering`？**  
  普通代码靠单元测试验证；而 Agent Skill 的好坏看“触发准不准、装了之后 AI 表现是否真的比没装更好”，必须做无技能基线和双盲 A/B 对比，所以必须走独立的技能工程线。
- **为什么小改动不走 M/L 级？**  
  防止流程过重；但如果 S 级执行到一半发现跨了超过 3 个文件或改了公共接口，`eng-flow` 会自动中途升级为 M 级，不会硬凑。
- **单点工具替代**：如果只是临时审一下当前分支代码、不想走完整 M 级流程，可直接输入 `/code-review` 或 `/blast-radius` 单点运行。

---

## 三、场景 ↔ 组件双向索引

| 组件 | 会在哪些典型场景中出场？ |
|---|---|
| `eng-flow` | 场景 1、2、3、6（所有多步工程任务的总入口） |
| `execution-gate` (`agate.py` + `gate_core.py`) | **全部场景**（只要发生工具调用或任务结束，始终在后台强制护航） |
| `docs_governance.py` + `docs-governance.yml` | 场景 6 及所有触及本仓库工作流/钩子/脚本/CI 的变更 |
| `ponytail` + `ponytail-mode` | 默认在全部编码场景以 `full` 档位生效；场景 7 可主动切档或审计 |
| `code-review` + `code_review_workflow.py` | 场景 2、3、6 的验证与交付前 |
| `skill-engineering` + `skill_eval_workflow.py` | 场景 5（新建、审计、发布 Agent Skill） |
| `install_plugin.py` | 场景 6（凡改动了仓库插件资产，需同步到本机 `~/.gemini/config/plugins/eng-flow/`） |
| `agy-dart_fast` | 全部代码检索、批量读取、原子编辑和短检查场景 |
| `github` MCP / `gh` CLI | 场景 2、3、6 的 PR 创建、分支保护查询与远程协作 |
