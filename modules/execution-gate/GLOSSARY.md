# Glossary

## Execution Gate（执行闸门）
挂在 Agent 工具调用与收尾生命周期上的确定性拦截层，通过脚本与退出码强制约束安全与验证闭环，而非依赖提示词自觉。

## Project Check（项目级质量闸）
安装到具体 Git 仓库中的本地质量门禁集合，在提交（`pre-commit` / `commit-msg`）与推送（`pre-push`）阶段执行代码、架构、文档与提交纪律检查。

## Language Profile（语言画像）
安装或检查项目级质量闸时，根据仓库特征文件（如 `pyproject.toml`、`package.json`、`tsconfig.json`）自动识别出的技术栈组合（Python、TS/JS 或混合全栈）。

## Layer Rule（分层边界规则）
声明在 `layer_rules.toml` 中的跨语言架构约束，用于禁止特定目录越层写库、越层引用其他模块或直连底层数据库驱动。

## Universal Guard（通用底层守卫）
不依赖项目是否安装了特定语言 Lint 工具（如 ESLint / Biome），由闸门内置、跨项目通用的高频工程红线检查集合。

## Tool Adapter（工具适配层）
位于宿主 Hook 与规则引擎之间的归一化边界，将原生工具与已知 MCP 工具统一映射为标准内部事件与路径列表，防止非原生通道绕过闸门。

## Dual-Track Scanner（双轨扫描器）
针对 TS/JS 的零依赖扫描架构：轨道 A 直接扫描原始文本以检出密钥泄露，轨道 B 经词法剥离（保留正则字面量与模板插值）后扫描代码逃逸与跨层导入。
