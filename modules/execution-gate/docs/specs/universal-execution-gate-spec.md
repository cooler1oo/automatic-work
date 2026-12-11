# Universal Multi-Language Execution Gate 规格说明书

> 状态：`ready-for-agent`（已通过 3 轮红队对抗性审查 Sign-off；关联决策见 [ADR-0001](../adr/0001-universal-multilang-execution-gate.md)，术语定义见 [GLOSSARY.md](../../GLOSSARY.md)）

## Problem Statement

在日常使用 AI Agent 开发跨语言项目（Python、TypeScript/JavaScript 及前后端混合 Monorepo）时，仅靠提示词约束存在明显失效风险：Agent 可能误拼高危命令、未读懂已有代码就直接盲改、改完代码或前端页面后未真正验证（或测试跑红却误报通过）就草率收尾。同时，原有的项目级质量闸门（Project Check）强绑定特定 Python 知识库目录结构，对 TS/JS 项目缺乏代码与架构边界保护，且原生 Hook 通道存在 MCP 工具绕过、测试假绿与人机 Git 钩子冲突风险。

## Solution

构建一套成熟、通用、低误报的**双层解耦通用执行闸门（Execution Gate）**：
- **第一层（全局对话执行闸门）**：自动运行于所有会话，通过统一的 **Tool Adapter** 接管原生工具与已知 MCP 工具，提供防误操作命令/路径护栏、收紧的“先调查再改（INV）”规则，以及区分测试与静态检查的“改完必验”收尾闭环。
- **第二层（多语言项目级质量闸 `/project-checks`）**：手动按需安装到 Git 仓库，自动识别仓库（含 Monorepo 一级子目录）的 **Language Profile**，提供零依赖的 **Dual-Track Universal Guard**（类型逃逸、静默吞错、调试残留与密钥泄露、前端越权引用）、跨语言声明式 **Layer Rule**、本地工具自适应（缺失时显式告警不静默跳过）以及人机共用的 Git 提交与文档纪律。

## User Stories

1. As a developer, I want dangerous shell commands targeting root/system/home directories, client installation trees, or client processes to be blocked before execution, so that an AI agent cannot accidentally damage my machine or kill the IDE.
2. As a developer, I want obfuscated or undecodable PowerShell encoded commands to be blocked before execution, so that unsafe commands cannot slip past safety checks.
3. As a developer, I want file write and edit tools to validate normalized real paths against protected directories, so that symbolic links, Windows 8.3 short paths, or extended path prefixes cannot be used to overwrite system or client installation files.
4. As a developer, I want the agent to be blocked from editing existing code or frontend files unless it has read the target file or matched it via search, so that blind edits over unfamiliar code are prevented.
5. As a developer, I want creating brand-new files and updating lock/snapshot files to be exempt from the pre-edit investigation block, so that normal project scaffolding and dependency updates are never disrupted.
6. As a developer, I want MCP fast-edit and batch-search tools (such as `agy-dart_fast`) to go through the same investigation, path safety, and verification tracking as native tools, so that using faster MCP tools never bypasses the gate.
7. As a developer, I want any code or frontend edit to immediately invalidate prior verification records, so that stale passing test results from before an edit can never approve new untested changes.
8. As a developer, I want failing test runs (non-zero exit codes or error output) and zero-test-collected runs to be rejected as verification proof, so that broken or empty test executions cannot pass the stop gate.
9. As a developer, I want test commands wrapped with error-masking operators (such as `|| true` or trailing commands after `;` that hide exit codes) to be rejected as verification proof, while still allowing valid multi-segment commands like `cd backend && pytest` and PowerShell 5.1 `cd frontend; npm test`.
10. As a developer, I want the gate to distinguish real test execution from static linting/typechecking, so that projects with a test suite cannot clear verification by only running a linter.
11. As a developer, I want projects without a test suite to fall back to static checks (such as `py_compile`, `tsc --noEmit`, or `ruff`), so that lightweight single-script projects remain smoothly verifiable.
12. As a developer, I want frontend file changes to require browser verification via Chrome/Edge DevTools MCP, local CDP, or the built-in browser subagent before finishing, so that UI regressions are caught visually and interactively.
13. As a developer, I want the stop gate to block each missing verification reason at most once per session to prevent infinite loops, while marking any second-attempt release with an explicit unverified audit flag and visible warning, so that unverified work is never silently hidden.
14. As a developer, I want to install a single unified project-level quality gate into any Python, TS/JS, or full-stack Monorepo Git repository, so that I do not have to maintain separate templates per language.
15. As a developer, I want the project gate to resolve repository ownership by walking up to the `.git` root and scanning top-level subdirectories for Language Profiles, so that working inside a Monorepo subdirectory still applies the right rules.
16. As a developer, I want TS/JS projects to be protected by a zero-dependency Dual-Track Universal Guard even before ESLint or Biome is installed, so that `@ts-ignore`, unexplained `as any`, empty `catch {}`, `debugger;`, leaked secrets, `.env` staging, and frontend imports of Node server modules are caught immediately.
17. As a developer, I want secret scanning to run on raw text while code-escape scanning runs on comment/string-stripped code that preserves regex literals and template interpolations, so that neither secret detection fails nor regex literals cause false-negative file truncation.
18. As a developer, I want test files (`*.test.*`, `*.spec.*`, `__tests__/`, `tests/`) to be exempted from `as any`, empty `catch {}`, and mock-secret false positives, so that writing unit tests remains frictionless.
19. As a developer, I want the project gate to adaptively invoke local `tsc --noEmit`, ESLint, or Biome when present, and emit an explicit warning (instead of silently passing) when `tsconfig.json` exists but `tsc` is missing, so that I never get a false sense of security.
20. As a developer, I want Python and TS/JS projects to share a declarative Layer Rule configuration that blocks forbidden cross-layer imports, write-SQL outside data layers, and direct database driver imports, so that architectural boundaries hold across languages.
21. As a developer, I want Git hooks (`pre-commit`, `commit-msg`, `pre-push`) to remain decoupled from Agent-only session state files, so that human developers committing from a terminal or auto-formatting code are never deadlocked.
22. As a developer, I want failed hook installations to avoid marking a repository as adopted, so that broken setups do not cause persistent stop-gate failures.

## Implementation Decisions

- **Threat Model & Layered Decoupling**: Formally define the system as a deterministic safety and quality guardrail (not an OS sandbox). Decouple Agent conversation state (managed by the global Execution Gate) from human-and-agent shared Git hooks (managed by Project Check); Git hooks must never depend on Agent session state files.
- **Unified Tool Adapter**: Introduce a normalized event contract between host hook payloads and the core rule engine. Map both native tools and known MCP tools (including `agy-dart_fast` batch read/search/edit/check tools and the built-in browser subagent) into canonical actions (`Read`, `Write`, `Edit`, `Search`, `Exec`, `BrowserVerify`) carrying normalized `file_paths[]` and command strings. Unknown MCP tools fail open and can be added via a central mapping table.
- **Windows-Safe Path Normalization Pipeline**: All protected-path checks for write/edit operations must pass through a unified normalization pipeline: resolve symlinks/junctions (`realpath`) -> strip Windows extended prefixes (`\\?\`, `\\?\UNC\`) -> normalize case (`normcase`) -> convert separators to `/` -> match by complete path-segment prefix.
- **Tightened Investigation Rule (`INV`)**: Require target-file `Read` or `Grep` match before modifying existing code/frontend files; plain directory listing (`list_dir`) no longer unlocks all descendant files. Exempt non-existent new files (`Write`) and lock/snapshot artifacts from `INV`, while still tracking new code/frontend files for verification.
- **Verification State Machine & Monotonic Invalidation**:
  - Any successful code/frontend edit immediately clears prior verification state (`last_edit_seq < last_verify_pass_seq`).
  - Split verification commands into `test` and `static_check` tiers; require `test` when a test suite is present in the workspace, falling back to `static_check` only when no test suite exists.
  - Reject commands containing `||` error masking or trailing commands after `;` that overwrite exit codes, while permitting `cd <dir>; <test_cmd>` (PowerShell 5.1) when the test command is the final segment.
  - Inspect post-tool output for non-zero exit codes and zero-test-collected patterns (`collected 0 items`, `no tests ran`, `0 passing`) to prevent false greens.
  - On second `Stop` attempt for an unverified reason, release to avoid infinite loops but persist an `unverified_release` audit record and emit a prominent stderr warning.
- **Monorepo Language Profile & Root Discovery**: Resolve `.git` root upward from the active `cwd` for adoption tracking and status checks. Detect Language Profiles across the repository root and first-level subdirectories (e.g., `backend/`, `frontend/`, `apps/*`, `packages/*`).
- **Dual-Track TS/JS Scanner**:
  - **Track A (Secrets & Staging)**: Scan raw text (without stripping strings) for high-risk secret prefixes and blocked `.env` staging, applying test-file path exemptions and explicit placeholder allowlists only where safe.
  - **Track B (Code Escapes & Architecture Imports)**: Preprocess TS/JS with a lightweight pure-Python lexer that strips `//` and `/* */` comments and plain strings while preserving line numbers, regex literals (via prior-token context detection), and template literal `${...}` expressions; then scan for `@ts-ignore`, uncommented `as any`, empty `catch {}`, `debugger;`, frontend server-module imports, and multi-line `import`/`export`/`require`/`import()` statements for Layer Rule enforcement.
- **Adaptive Local Tooling without Silent Degradation**: Invoke local `tsc --noEmit` and ESLint/Biome when available. If `tsconfig.json` exists but `tsc` cannot be found, emit an explicit warning rather than silently reporting success. Only record repository adoption when hook installation exits with code 0.

## Testing Decisions

- **Testing Philosophy**: Test external observable behavior at the highest practical seams—hook subprocess stdin/stdout JSON contracts, CLI exit codes/stdout, and scanner violation outputs—without coupling tests to internal helper structures.
- **Primary Testing Seams**:
  1. **Hook Adapter Seam**: Invoke the hook adapter subprocess with realistic Antigravity JSON payloads (`session`, `pre`, `post`, `stop`) covering native tools, `agy-dart_fast` MCP tools, Windows path normalization, `INV` tightening/exemptions, test vs. static-check verification, PowerShell 5.1 `;` handling, `||` masking rejection, zero-test rejection, and unverified second-stop audit logging.
  2. **Dual-Track Scanner & Layer Rule Seam**: Feed synthetic TS/JS and Python source strings into the scanner and architecture checker, specifically verifying regression cases for regex literals (`/https?:\/\//`, `/\/\*/`), template interpolations (`` `${x as any}` ``), multi-line imports, secret detection on raw text, and test-file exemptions.
  3. **Project Check CLI Seam**: Run the project check CLI against temporary Git repositories (Python-only, TS/JS-only, and Monorepo full-stack) to verify `--status`, `--install` failure non-adoption, adaptive `tsc` missing warning, and cross-language `--mode arch` enforcement.
- **Prior Art**: Build directly on the existing subprocess-based hook adapter test suite and temporary-repository project-check test suite in the plugin's `tests/` directory.

## Out of Scope

- Operating-system-level sandboxing or kernel/container isolation against intentionally malicious code execution.
- Full TypeScript compiler AST or `tsconfig.json` `paths` / barrel-file transitive dependency graph resolution inside the zero-dependency Python scanner (delegated to `tsc` or project CI).
- Automatic installation or network downloading of Node.js packages (ESLint, Biome, TypeScript) into user repositories.
- Hard-blocking `console.log` by default across all TS/JS files (kept opt-in to avoid noise in CLI/scripts).

## Further Notes

- This specification was refined through 3 rounds of adversarial red-team review, resolving 5 P0 vulnerabilities and 6 P1 design/UX defects before sign-off.
- Because `execution-gate` is a local Antigravity plugin without an external issue tracker configured, this specification is published directly in the plugin's `docs/specs/` directory.
