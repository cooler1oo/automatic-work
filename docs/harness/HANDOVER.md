# 使用者交接指南（5 分钟上手手册与治理体系）

> 这份交接指南专门写给**不需要懂复杂编程的日常使用者**。拿到这套新体系后，照着下面 6 步，你立刻就能把自己的 Harness 管起来。

---

## 1. 从哪里开始阅读？
- 打开仓库里的 [docs/harness/README.md](README.md)（仓库首页 `README.md` 顶部也有直达链接）。
- 跟着 [学习路线 learning-path.md](learning-path.md) 先花 15 分钟看懂全局图和人机分工，其他章节**不用一口气读完，当字典随用随查**。

## 2. 如何快速查找某个组件？
- 打开 [component-inventory.md](component-inventory.md)，用浏览器或编辑器的 `Ctrl+F` 搜组件名字（比如 `tdd`、`ponytail`、`execution-gate`、`github`）。
- 表格最后一列直接点 **[查看]** 就能跳到该组件的通俗讲解、使用方式和注意事项。

## 3. 如何根据手头任务找工作流？
- 不要去背 46 个技能名！直接打开 [workflows-and-scenarios.md](workflows-and-scenarios.md) 第一张表，对照你现在想干的事（小修、新功能、排查报错、造新技能、整理代码），照着抄提示词就行。
- 实操步骤可以直接复制 [tutorials.md](tutorials.md) 里的模板。

## 4. 如何看懂组件说明里的“状态标签”？
- `enabled-active`：已装好且正常启用，AI 会按需自动用，你也可以手动 `/名字` 叫它。
- `enabled-user-only`：已装好，但**只有你主动输入 `/名字` 才会启动**，防止 AI 擅自跑重型重构。
- `runtime-verified` vs `static-verified`：前者表示我们真跑过并拿到了运行输出证据；后者表示我们逐行核对过源码和配置确认存在，但未在本次验收中单独触发全流程运行。

## 5. 如何查看每次文档变更、门禁检查与同步状态？
- **看最近改了什么**：打开 [CHANGELOG.md](CHANGELOG.md)，看最上面那一条「面向使用者的变更摘要」，全是大白话。
- **一键检查文档和系统有没有脱节**（在仓库根目录打开终端运行）：
  ```powershell
  python scripts/install_plugin.py --verify
  python scripts/docs_governance.py --check-all --mode working-tree
  ```
  两条都显示通过（退出码 0）= 本机插件与仓库完全一致 + 手册与实际代码完全同步。
- **在 GitHub PR 上看门禁结果**：打开任意 Pull Request 页面，往下拉到最底部的 Checks 区域，确认 **`PR 快检查 / fast`** 和 **`文档同步治理门禁 / docs-governance`** 都是绿色对勾（✅）。只要有红叉（❌），启用 `main` 分支保护后 GitHub 会直接锁住合并按钮，点击红叉旁的 **Details** 就能看到具体缺了哪份文档或哪条测试。

## 6. 日常遇到问题怎么办？
- 看不懂 AI 正在干什么 → 在对话框直接输入 **`/wait-what`**，让它立刻用大白话解释。
- 遇到拦截报错或测试失败 → 打开 [troubleshooting.md](troubleshooting.md)，搜报错里的英文关键词（如 `PROTECT_MAIN`、`CIRCUIT_OPEN`、`DOCS_GOVERNANCE`），照着“安全解决方法”操作即可。
- 遇到紧急情况实在来不及同步文档 → 只有**你明确批准**后才能在 `docs/harness/waivers.json` 登记有时效的紧急例外（详见 [maintenance-and-governance.md](maintenance-and-governance.md#53-受控紧急例外emergency-waiver)），AI 不能自己给自己批假条。
