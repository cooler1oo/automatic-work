# Antigravity 全量插件健康度体检与安全升级记录

> **体检日期**：2026-12-11  
> **脱敏说明**：本仓库为公开仓库，所有本机路径均以 `%USERPROFILE%` / `~` 代替，不含个人凭据或主机标识。

---

## 1. 全部 9 个插件体检与版本状态

| 插件名 | 体检前版本 | 体检后版本 | 上游仓库状态 | 本地改造情况 | 处置结果 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `agy-dart` | `1.21.18` | `1.21.18` | 最新（2026-12-10） | 无 | 保留现状，不混装 `agy-fast`（见 [ADR-0001](adr/2026-12-11-0001-keep-agy-dart-over-agy-fast.md)） |
| `antigravity-zh-prompt` | `1.0.0` | `1.0.0` | 最新 | 无 | 保留现状 |
| `execution-gate` | `1.5.0` | `1.5.0`（含本机编码修复） | 最新（`b78b389`） | 新增 Windows GBK `stdio` 兼容修复 | 已修复 `checks/run.py` 在 GBK 终端报 `UnicodeEncodeError` 的实坑并跑通测试 |
| `chrome-devtools-plugin` | `1.10.1` | 保持暂不升级（待定去留） | 上游 `v1.16.0`（2026-12-09） | 仅含 6 个调试 `SKILL.md`，**无 `mcp_config.json` 且当前未挂载 `chrome-devtools` MCP** | 平时用内置 `browser` 子代理即可；若不另配 `chrome-devtools-mcp` 服务端，可保持不动或直接停用 |
| `mattpocock-skills` | `fe3b143`（11-30） | `de544d8`（12-10） | **已安全升级至最新** | 保留全部 4 类 Antigravity 适配改造 | 已通过 stash + fast-forward + 人工解冲突升级，27 个技能完整可用 |
| `ponytail` | `ebd8654`（11-22） | `14f133a`（12-11） | **已安全升级至最新** | 保留全部 3 类 Antigravity 适配改造 | 已 0 冲突快进升级，Windows 钩子测试 13/13 通过 |
| `agent-skills` | `0.7.0` | `0.7.0` | 裁剪自建版 | 仅留 4 个工程专项技能 | 保留现状，无冲突 |
| `obsidian-prism` | `1.0.8` | **`1.0.9`（已升级）** | **已安全升级至 `v1.0.9`**（2026-12-09） | 保留全部用户配置（`preservedConfig: true`） | 官方 `npm run install:plugin` 部署完成，`--status` 自检守护/思考翻译/壁纸通道全部就绪 |
| `user-preferences` | `1.0.0` | `1.0.0` | 个人自建 | 无 | 保留现状 |

---

## 1.5 非插件直装独立 Skills（共 10 个）核查明细

覆盖 `~/.gemini/config/skills/`（8 个）与 `~/.agents/skills/`（2 个）：

| Skill 名称 | 所在目录 | 上游来源 / 本机锚点 | 上游最新状态 | 是否本机改造 | 客观建议 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `ui-styling` | `~/.gemini/config/skills/` | `nextlevelbuilder/ui-ux-pro-max-skill@95b29e8302` | **已安全升级至最新**（含 Windows 非 UTF-8 stdout 崩溃修复 #650） | 否 | 已同步最新并更新 `.source.json` |
| `ui-ux-pro-max` | `~/.gemini/config/skills/` | `nextlevelbuilder/ui-ux-pro-max-skill`（待确认升级） | 实测差 19 个内容变更 + 9 个新增文件（含 `pyside6-qss.csv`、中文检索别名与暗色模式误判修复） | 否（无独有本地文件） | **强烈建议同步最新** |
| `humanizer-zh` | `~/.gemini/config/skills/` | 无 `.source.json` | 本地版 | **是**（存在 `.skill-policy-backup` 与 `SKILL.md.bak-manual-20261129-1320`） | **严禁覆盖**，保留本地改写 |
| `skill-authoring` | `~/.gemini/config/skills/` | `anthropics/skills@e4bb5d960d` (`base`) | 该目录最新停在 2026-04-20（仅版权头） | **是**（中文深度改写版） | 无需更新，保留本地版 |
| `mermaid-diagrams` | `~/.gemini/config/skills/` | `softaworks/agent-toolkit@3027f20f31` | 该目录最后改动 2026-02-01（已是最新） | 否 | 无需更新 |
| `algorithmic-art` | `~/.gemini/config/skills/` | `anthropics/skills` | 该目录最新停在 2026-04-20（仅版权头） | 否 | 无需更新 |
| `ai-era-ci` | `~/.gemini/config/skills/` | 本地独立来源 | 无独立 GitHub 上游 | 本地自维护 | 保持现状 |
| `lucide-icons` | `~/.gemini/config/skills/` | 本地独立来源 | 无独立 GitHub 上游 | 本地自维护 | 保持现状 |
| `hindsight-coding-agent` | `~/.agents/skills/` | 本机 Hindsight 记忆插件配套 | 随 Hindsight 维护 | 配套技能 | 随 Hindsight 统一升级 |
| `hindsight-coding-agent-setup` | `~/.agents/skills/` | 本机 Hindsight 记忆插件配套 | 随 Hindsight 维护 | 配套技能 | 随 Hindsight 统一升级 |

---

## 2. 本机改造插件档案（防日后误覆盖）

### 2.1 `mattpocock-skills`

- **本地改造点与意图**：
  1. **Antigravity 插件化包装（未跟踪文件）**：新增 `plugin.json`（声明 27 个保留技能）、`rules/AGENTS.md`（确立 Mat 主流程优先于 Ponytail，完成 Claude 到 Antigravity 术语映射）及 `docs/upstream-AGENTS.md` 备份。
  2. **去重根目录符号链接**：删除根目录 `AGENTS.md`（原指向 `CLAUDE.md`），防止与 `rules/AGENTS.md` 重复加载。
  3. **技能调用语法适配**：将多份 `SKILL.md` 中的 Claude 专属写法 `Call the Skill tool` 替换为 Antigravity 的 `Activate the ... skill`。
  4. **裁剪未成熟与非通用技能**：删除 `skills/in-progress/` 与 `skills/misc/` 目录，保持技能清单精简。
- **本次升级合入的主要上游改进（`fe3b143` -> `de544d8`，27 个提交）**：
  - `code-review` 支持评审未提交的工作区改动（#1532）
  - `grilling` 明确“完成意味着所有事实均已核实”（#1574），并在子代理探索期间停止继续发问（#1553）
  - `handoff` 增加生成日期与状态可能过时的提醒（#1554）
  - `implement-spec` 增强 PR body 重写（#1546）、评审报告自动评论到 PR（#1537）与调试委托（#1556）
  - `implement` 拉取 ticket 时同步拉取关联 spec（#1548）
  - `improve-codebase-architecture` 在 grilling 前先加载 `domain-modeling`（#1539）
  - `domain-modeling` / `setup-matt-pocock-skills` 增强 `GLOSSARY-MAP` 引导（#1550~#1552）

### 2.2 `ponytail`

- **本地改造点与意图**：
  1. **Antigravity 插件化与钩子适配（未跟踪文件）**：新增 `hooks.json`、`hooks/antigravity-hook.js`、`rules/AGENTS.md`（声明从属于 Mat 主流程）、`docs/AGENTS-full.md`、`docs/upstream-AGENTS.md` 及 `docs/upstream-commands/`。
  2. **补全插件元数据**：在 `plugin.json` 中补充 `version` 与 `logo` 字段。
  3. **清理不兼容入口**：删除根目录 `AGENTS.md` 及 Gemini CLI 风格的 `commands/ponytail-*.toml`（已备份）。
- **本次升级合入的主要上游改进（`ebd8654` -> `14f133a`，17 个提交）**：
  - **Windows 钩子关键修复**：修复共享启动器在 Windows PowerShell 与 `cmd.exe` 下的兼容问题（#1453）
  - **钩子配置容错**：忽略未知模式标志（#1559），防止解析失败或中断写入破坏 `config.json`（#1258、#1623）
  - **会话账本与统计修复**：修复子代理耗时统计、worktree 会话合并、并发写入串行化及跳过二进制文件搜索（#1417、#1593~#1624）

---

## 3. 本机实坑修复：`execution-gate` Windows GBK 编码兼容

- **问题现象**：在未设置 `PYTHONUTF8=1` 的 Windows 默认 GBK 终端中执行 `checks/run.py --status` 时，因输出 `✓`/`✗` 触发 `UnicodeEncodeError` 导致退出码 3。
- **修复方式**：在 `execution-gate/checks/run.py` 的 `main()` 入口增加 `_configure_stdio()`，自动将 `sys.stdout` / `sys.stderr` 重配为 `utf-8`（`errors="replace"`）。
- **验证结果**：在强制 `PYTHONIOENCODING=gbk` 且取消 `PYTHONUTF8` 的环境下运行 `--status` 退出码 `0` 且正常输出；`execution-gate` 自带 `tests/test_checks.py` 全部通过。
