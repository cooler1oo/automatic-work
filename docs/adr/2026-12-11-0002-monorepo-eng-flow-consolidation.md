# 0002：以 `eng-flow` 为单一 Monorepo 总控插件收编五块能力并并入 `execution-gate`

在将 Gemini 网页端 Task 模式工作流体系移植并升级为 Antigravity 原生工作流时，我们决定将 `automatic-work` 仓库作为唯一主仓库（Monorepo），打包为单一全局插件 `eng-flow`，收编五块核心能力（`eng-flow` 33 核心技能、`mattpocock-skills` 未重复的 8 项周边技能、`ponytail` 精简约束子模块、`agent-skills` 4 项专家检查清单、自研 `execution-gate` 硬闸门），并在全局停用已被收编的旧独立插件。原独立仓库 `cooler1oo/antigravity-execution-gate` 通过 `git subtree` 完整并入本仓库（保留历史并同步本机热修），之后归档为只读。

## Considered Options

- **方案 A（采纳）：Monorepo 五合一内化托管 + 上游追踪精选补强**。以 `eng-flow` 为权威单一真相源（去重时一律保留 `eng-flow` 版本、淘汰旧插件重复项），通过 `modules/` 分层组织、统一 `plugin.json` 注册与 `install_plugin.py` 零漂移安装，并维护 `upstream-manifest.json` 定期监控 `mattpocock/skills` 与 `DietrichGebert/ponytail` 上游更新后精选补强；第三方工具底座（`agy-dart`、`chrome-devtools-plugin`、`obsidian-prism`、`swarm`）与个人私有叠加层（`user-preferences`）保持外部独立协同。
- **方案 B（否决）：增量叠加插件，继续保留本机 `mattpocock-skills` / `ponytail` / `execution-gate` 独立运行**。虽初期搬运量少，但 18 个重名技能与多套 `hooks.json` 长期并行会产生触发歧义、版本漂移与跨仓库维护割裂，违背“统一专属整合工作流”的长期目标。
- **方案 C（否决）：使用 `git submodule` 外链引用 `antigravity-execution-gate`**。需要继续维护两个独立 Git 仓库并频繁同步子模块指针，无法在一次提交内联动演进工作流与硬闸门。

## Consequences

- 全局工程控制面收敛为单一 `eng-flow` 插件，彻底消除多插件同名冲突与跨仓库漂移（包括已发现的 `checks/run.py` 本机热修不同步问题）。
- `agent-skills` 4 项专家清单下沉为 `contracts/checklists/*.md` 固定挂载到对应流水线阶段，零能力损失且降低漏检风险；仅淘汰冲突/无用项（`ask-matt`、`ponytail-gain`）并合并 `ponytail-help` 与双份 `validate_skill.py`。
- 本仓库承担统一维护与测试责任：需在 Phase 0 并入 `execution-gate` 后做一次除旧体检，清理其滞后于最新模板仓库的过时内容，并通过 `layer_rules.toml` 强制校验模块间单向契约依赖。
