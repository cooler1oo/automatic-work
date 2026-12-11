# AGENTS.md

Python 骨架常驻护栏；检查命令见 `pyproject.toml` 与 `.github/workflows/`。

## 工作流

- **入口**：工程任务走 `eng-flow`（S/M/L 自动分档、实证门禁、阶段 `handoff`）。
- **自主边界**：技术方案自主择优；仅在产品意图访谈、阶段 `handoff`/真机验收、不可逆安全闸门或 2 次熔断时停顿。
- **GitHub**：仅远程 Issue/PR/分支操作前检查 `@GitHub` MCP Server（不可用且无本地替代时再暂停）；纯本地或离线任务直接推进。

## 不可机械化底线

可由 lint、类型检查、SAST、secret scanning 拦截的规则优先固化进 `.pre-commit-config.yaml` 与 CI，再删对应散文。

- **优先级**：**正确性 = 安全 > 简单性 > 可维护性 > 性能**，不为低优先级跳过验证。
- **需求冲突**：逐字引用冲突原文并停顿提问；新增假设显式列出。
- **实证完成**：跑通 `ruff check .`、`ruff format --check .`、`mypy`、`pytest` 并核对可观察行为；绝不为绿灯删除、注释或弱化断言。
- **范围纪律**：日常只改目标行为，范围外只报告；显式重构或确认废弃时彻底删除死代码，不留备份或转发垫片。

## 环境暗坑

- `scripts/related_tests.py` 必须保留 `.as_posix()`：否则 Windows 反斜杠与 `git diff` 失配，会选出 0 个测试却误报绿灯。
- 慢测试标 `@pytest.mark.slow`（PR 跳过，`main-full.yml` 全量跑）；架构决策同步记入 `docs/adr/`。
