---
name: cut-half
description: "Aggressively delete dead code, redundant abstractions, forwarding shims, and glue layers to cut a module or codebase in half while proving zero observable behavior regression. Use when invoking /cut-half, simplifying over-engineered modules, or deleting dead code and unnecessary wrappers. Do not use for auditing prose docs or agent rules (use no-prose) or optimizing runtime speed (use perf-100x)."
disable-model-invocation: true
---
# Cut Half

## Ambitious Target

**Delete half the target codebase without breaking anything.** Challenge every abstraction layer, wrapper, indirection, compatibility shim, and duplicate code path to justify its existence. Brainstorm freely across structural collapse, inlining, and redesign rather than settling for cosmetic cleanup.

## Safety and Empirical Guardrails

1. **Baseline metrics and behavior lock**: Record baseline LOC and file counts for the target scope. If critical public behavior lacks test coverage, add characterization tests before deleting so regressions fail loud.
2. **Zero silent behavior loss**: Never delete code whose purpose is unverified, never drop required user-facing behavior or safety checks, and never weaken or delete valid assertions to stay green.
3. **Incremental verifiable slices**: Delete in small, coherent slices (one obsolete layer, shim, or dead path at a time). After each slice, immediately run the relevant test suite and typecheck/lint gates; if any check fails, revert that slice before proceeding.
4. **No half-deletions**: Once a legacy path or wrapper is confirmed obsolete and green, remove it completely rather than leaving backup files or forwarding shims.
5. **Final empirical proof**: Run the full relevant test suite, typecheck/lint gates, and `blast-radius` on the final diff, and report before/after LOC and file counts.

## Execution Mode

Run as a standalone empirical loop. Propose escalating into `eng-flow` L-tier only if the simplification crosses multiple modules and requires multi-session coordination.
