# 学习路线与日常速查工具

> 你**不需要**把这 112 个组件的技术细节全部背下来。这套学习路线的目标是让你在 1~2 小时内建立清晰的全局地图，以后遇到事知道“该翻哪一页、该问哪句话、怎么判断对不对”。

---

## 一、五阶段循序渐进学习路线

### 阶段 1：建立全局认知（15 分钟）
- **阅读**：[主手册入口 README.md](README.md)（重点看第二章）+ [系统架构 architecture.md](architecture.md)（看懂两张流程图即可）。
- **过关自检**：
  - [ ] 我能分清“软规范（Rules）”和“硬闸门（Hooks / CI）”有什么区别。
  - [ ] 我知道改动仓库代码后，为什么还要跑 `scripts/install_plugin.py` 才会同步到本机 Antigravity。

### 阶段 2：掌握核心词汇与分工（15 分钟）
- **阅读**：[专业术语词典 glossary.md](glossary.md) + [工作流场景指南 workflows-and-scenarios.md](workflows-and-scenarios.md)。
- **过关自检**：
  - [ ] 遇到小修、中功能、大重构、造新技能，我知道各自该走 `S` / `M` / `L` / `skill-engineering` 哪条线。
  - [ ] 我知道哪几类高风险操作 AI 不能自己拍板、必须等我同意。

### 阶段 3：认识常用高频组件（20 分钟）
- **按需精读**：
  - 重点看 [hooks-and-gates.md](components/hooks-and-gates.md)（明白为什么有时会被拦住）。
  - 浏览 [skills-workflow-core.md](components/skills-workflow-core.md) 中的 `eng-flow`、`grill-with-docs` 和 [skills-build-and-verify.md](components/skills-build-and-verify.md) 中的 `tdd`、`code-review`、`blast-radius`。
  - 其余组件不用背，需要时去 [component-inventory.md](component-inventory.md) 按名字查就行。

### 阶段 4：跟着做一次实战与排障演练（20 分钟）
- **实操**：照着 [tutorials.md](tutorials.md) 里的实战 2 和实战 3，在终端亲手跑一遍 `install_plugin.py --verify` 和 `docs_governance.py --check-all --mode working-tree`。
- **翻阅**：快速扫一遍 [troubleshooting.md](troubleshooting.md)，混个眼熟，以后真报错时直接按关键词搜。

### 阶段 5：成为系统掌控者（15 分钟）
- **阅读**：[maintenance-and-governance.md](maintenance-and-governance.md) + [HANDOVER.md](HANDOVER.md)。
- **过关自检**：
  - [ ] 我会用 4 条巡检命令判断当前 Harness 和手册是否健康同步。
  - [ ] 我会看 `CHANGELOG.md` 里的用户变更摘要，也知道 GitHub PR 上的 `docs-governance` 检查怎么看。

---

## 二、新手常见误区（避坑卡片）

1. **误区：“AI 嘴上说测试都通过了、文档都更新了，我就直接合并吧。”**  
   **真相**：永远以机器证据为准——看终端真实测试输出 + 本地 Stop 闸门通过 + GitHub PR 上 `docs-governance` 与 `fast` 均为绿灯。
2. **误区：“每次改一点小功能，都要让 AI 把整本手册重新生成一遍。”**  
   **真相**：严禁整本重写！本体系实行**增量更新**，`docs_governance.py` 会精确指出受影响的 1~2 份文档，其余章节保持不动。
3. **误区：“我在 `AGENTS.md` 里写了一句‘必须更新文档’，就算有强制门禁了。”**  
   **真相**：写在 `AGENTS.md` 里只是软规范；真正的强制门禁是 `execution-gate` 的 `Stop` 钩子（退出码 2 阻断）+ GitHub `main` 分支的 Required Status Check。
4. **误区：“被 `execution-gate` 拦住就是系统出 Bug 了，想办法绕过去。”**  
   **真相**：95% 的拦截是在保护你（比如在 `main` 分支直接改代码、没跑测试就想结束、连续失败 2 次陷入死循环）。先看 [troubleshooting.md](troubleshooting.md) 按提示解决根因。

---

## 三、日常一页纸速查表（贴在手边）

| 我想干嘛 | 直接这样做 |
|---|---|
| 听不懂 AI 刚才做了啥 | 对话里直接发 `/wait-what` |
| 觉得 AI 写太复杂 | 发 `/ponytail ultra` 或 `/ponytail-review` |
| 启动一个正经开发任务 | 直接说需求 + “按 eng-flow 推进” |
| 把重复流程变成新技能 | 说“按 skill-engineering 帮我沉淀成技能” |
| 检查本机插件和仓库有没有漂移 | `python scripts/install_plugin.py --verify` |
| 检查手册和代码有没有脱节 | `python scripts/docs_governance.py --check-all --mode working-tree` |
| 跑快速自动化测试 | `python -m pytest tests/ -m "not slow" -q` |
| 查最新改动对我的影响 | 打开 [CHANGELOG.md](CHANGELOG.md) 最顶部一条 |
