---
name: prove-invariants
description: "Surface implicit invariants in a module or state machine, construct runnable counterexamples that violate them, and refactor types or boundaries so illegal states become unrepresentable. Use when invoking /prove-invariants, auditing state invariants, or eliminating scattered defensive runtime checks. Do not use for general property-test or crash-recovery hardening (use harden-tests)."
disable-model-invocation: true
---
# Prove Invariants

## Ambitious Target

**Find every implicit invariant in the target code, then either prove it holds or produce a concrete counterexample that breaks it.** Push further to **make illegal states unrepresentable** so scattered defensive runtime checks become statically impossible by construction. Explore freely across type-system redesign, state machines, algebraic data types, model checking, or adversarial input synthesis.

## Safety and Empirical Guardrails

1. **No hand-waving proofs**: A prose claim that "this cannot happen" proves nothing. Every counterexample must be a real, runnable reproduction; every structural fix must make the bad state fail at compile/typecheck time or be rejected at a single explicit boundary.
2. **Preserve external contracts**: Do not silently break valid public inputs, wire formats, or backwards-compatible storage contracts without explicit approval.
3. **Empirical verification**: Verify that every discovered counterexample fails before the fix and passes (or becomes unrepresentable) after, with full typecheck, tests, and `blast-radius` green.

## Execution Mode

Run as a standalone empirical loop. Propose escalating into `eng-flow` L-tier only if enforcing the invariant requires a repo-wide schema or multi-module architecture migration.
