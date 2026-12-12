# automatic-work

Antigravity 工作流设计与规范档案仓库（承载 `eng-flow` v1.0.0 插件与完整 Harness 知识基准治理体系）。

- **📘 Harness 完整使用与学习手册（首选入口）**：见 [docs/harness/README.md](docs/harness/README.md)（面向非专业使用者的全局入门、架构图、112 个组件全量百科、场景指南、端到端教程、故障排查、学习路线与双层文档同步治理）。
- **🤝 使用者交接指南 & 验收报告**：见 [docs/harness/HANDOVER.md](docs/harness/HANDOVER.md) · [docs/harness/ACCEPTANCE-REPORT.md](docs/harness/ACCEPTANCE-REPORT.md) · [docs/harness/CHANGELOG.md](docs/harness/CHANGELOG.md)。
- **历史基线档案与架构决策**：见 [docs/2026-12-11-antigravity-baseline.md](docs/2026-12-11-antigravity-baseline.md)、[docs/2026-12-11-plugin-health-audit.md](docs/2026-12-11-plugin-health-audit.md)、[GLOSSARY.md](GLOSSARY.md) 与 [docs/adr/](docs/adr/2026-12-11-0001-keep-agy-dart-over-agy-fast.md)。

---

## 附：Python 仓库骨架与分层 CI 说明（供新建业务项目参考）

> **日常使用提示**：如果你只是使用本仓库的 Antigravity Harness 与 `eng-flow` 工作流，只需直接阅读顶部的 [docs/harness/README.md](docs/harness/README.md) 即可，**不需要**按下面步骤克隆模板或删除 `app/`。下方说明仅保留给基于本骨架新建 Python 业务项目时参考。

检查拆成三个时候：

| | 什么时候跑 | 查什么 | 放在哪 |
|---|---|---|---|
| ① | 每次 `git commit` 之前 | 格式、lint、文档治理（几秒） | `.pre-commit-config.yaml` |
| ② | 开 PR 时 | 相关测试（限时 5 分钟）+ 独立文档同步治理门禁 | `.github/workflows/pr-fast.yml` · `.github/workflows/docs-governance.yml` |
| ③ | 合进 `main` 之后 | 全部测试，含慢测试 + 主分支知识基准全量一致性 | `.github/workflows/main-full.yml` · `.github/workflows/docs-governance.yml` |

## 开始用

1. 点右上角 **Use this template** → 建你自己的仓库
2. 本地克隆后装一次钩子：

   ```bash
   pip install -e ".[dev]"
   pre-commit install
   ```

3. 把 `app/` 换成你的代码，`tests/` 换成你的测试
4. 改了依赖，记得同步改 `pyproject.toml` 里的 `[project.optional-dependencies]`

## 三个地方可能要改

| 要改什么 | 改哪 |
|---|---|
| 安装命令不是 `pip install -e ".[dev]"` | `pr-fast.yml` / `main-full.yml` 里那行 `run:` |
| Python 版本不是 3.12 | 两个 workflow 里的 `python-version` |
| 默认分支不叫 `main` | `main-full.yml` 的 `branches:` |

## 慢测试怎么标

```python
import pytest

pytestmark = pytest.mark.slow  # 整个文件都是慢测试
```

或者单个函数上加 `@pytest.mark.slow`。

## 两个人踩过的坑（已修，别改回去）

- `scripts/related_tests.py` 里用 `.as_posix()` 而不是 `str(path)`：Windows 上路径是反斜杠，跟 `git diff` 给的正斜杠对不上，会导致**一个测试都不选却显示绿灯**。
- `batch.py`（本模板未包含）里的 `HEAVY` 命令用双引号：`shell=True` 在 Windows 走 cmd.exe，不认单引号。

## 这个模板没包含什么

- ④ 特性开关、攒批：需要真实用户量或大量 PR 才有意义，按需再加
- JS/TS 版：`pr-fast.yml` 里有注释说明怎么换成 Vitest
