# 0001：保留 agy-dart，不安装或双开 agy-fast

在评估是否引入开源加速插件 `INK-Q/agy-fast` 时，我们核实了本机 `agy-dart` 已直接复用并集成了 `agy-fast` 的核心批量工具，且与 `execution-gate` 硬闸门原生适配。因此决定继续保留 `agy-dart`，不安装 `agy-fast`，也不长期维护双仓 fork 嫁接。

## Considered Options

- **方案 A（采纳）：保留 `agy-dart`，不安装 `agy-fast`**。保留长对话上下文保护（SQLite FTS5、大日志沙盒、重复读去重、KV-Cache 监控）及与 `execution-gate` 的零改造兼容；若后续确实需要 `agy-fast` 上游单个增量特性，再向上游提轻量 Issue 或单点 PR。
- **方案 B（否决）：同时安装 `agy-dart` 与 `agy-fast`**。两者均带 `always_on` 规则、`SessionStart` 快照钩子和高度重叠的 eager MCP 工具定义，共存会造成双重 Token 开销与工具路由打架，且 `execution-gate` 未适配 `mcp_agy-fast_fast_*` 会产生硬闸门绕过漏洞。
- **方案 C（否决）：卸载 `agy-dart` 改用纯 `agy-fast` 并补改 `execution-gate`**。虽更轻量且能立刻获得 `skeleton`/`symbol`/`related` 等增量特性，但会失去长对话日志沙盒与防爆上下文能力，当前收益不足以抵消能力损失与维护成本。

## Consequences

- 维持单一加速工具路由，不增加固定上下文前缀负担。
- `execution-gate/scripts/agate.py` 无需新增 `mcp_agy-fast_fast_*` 映射即可保持完整闭环。
- 暂不享有 `agy-fast` 上游最新的独立 `quick_outline (skeleton)`、`symbol`/`related` 检索与 `--cli` 模式，随 `agy-dart` 上游演进自然吸收。
