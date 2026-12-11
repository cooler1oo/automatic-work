---
name: implement
description: "Implement a single ticket or coherent single-branch plan using architect, TDD, empirical verification, blast-radius, and code-review with a 2-failure circuit breaker. Use when invoking /implement, building one ticket, or running an M-tier single-session build. Do not use for multi-ticket parallel worktree specs (use implement-spec) or full lifecycle routing (use eng-flow). （如执行单个工单、单分支编码实现与实证验证）"
---
# Implement

Implement a single ticket or coherent single-branch plan cleanly and verify it empirically.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. Ask only if the reference is ambiguous.

## Steps

1. **Lock boundaries**: When crossing function or module boundaries without a locked contract, run `architect` first to settle types, data shapes, and ownership before writing logic.
2. **Build test-first**: Call `tdd` where possible at pre-agreed seams.
3. **Continuous empirical checks**: Run typechecking and targeted test files regularly, then run the full test suite and real empirical verification commands at the end (never claim done on "compiles" alone).
4. **Safety and review gates**: Run `blast-radius` on the final diff to prove the core safety fact with real code, followed by a single-pass two-axis `code-review`. (When orchestrated inside `eng-flow`, report these results so the outer pipeline does not duplicate them.)
5. **In-place fix with circuit breaker**: Fix all P0/P1 findings in place on the current branch, add a regression or property test, and re-run empirical checks (log P2 suggestions without blocking). If the same gate fails after 2 consecutive fix attempts, stop patching and empirically test the underlying premise (`Attack the Premise`).
6. **Safe commit**: Verify the active branch is NOT `main`/`master` (create a feature branch if needed) before committing verified work.
