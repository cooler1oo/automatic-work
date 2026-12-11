# automatic-work

Antigravity 工作流设计与规范档案仓库（基于 `ai-era-ci-template` Python 骨架创建）。

- **当前环境规范与闸门基线**：见 [docs/2026-12-11-antigravity-baseline.md](docs/2026-12-11-antigravity-baseline.md)（已脱敏，涵盖定制体系、原生 `run_workflow` 规范、软规范优先级、硬闸门 Hooks 与仓库 CI 现状）。
- **全量插件健康度体检与本机改造档案**：见 [docs/2026-12-11-plugin-health-audit.md](docs/2026-12-11-plugin-health-audit.md)。
- **核心术语表与架构决策**：见 [GLOSSARY.md](GLOSSARY.md) 与 [docs/adr/2026-12-11-0001-keep-agy-dart-over-agy-fast.md](docs/adr/2026-12-11-0001-keep-agy-dart-over-agy-fast.md)。

检查拆成三个时候：

| | 什么时候跑 | 查什么 | 放在哪 |
|---|---|---|---|
| ① | 每次 `git commit` 之前 | 格式、lint（几秒） | `.pre-commit-config.yaml` |
| ② | 开 PR 时 | 只跑和这次改动相关的测试，限时 5 分钟 | `.github/workflows/pr-fast.yml` |
| ③ | 合进 `main` 之后 | 全部测试，含慢测试 | `.github/workflows/main-full.yml` |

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
