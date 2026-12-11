---
name: perf-100x
description: "Drive order-of-magnitude speedups (100x faster), cold-start reductions, or dependency and bundle slimming (80% leaner) with unconstrained solution exploration bounded by strict correctness and empirical benchmark proof. Use when invoking /perf-100x, optimizing slow hot paths, cutting cold-start latency, or shrinking bloated dependencies. Do not use when only vetting an existing benchmark number without changing code (use benchmark-checklist)."
disable-model-invocation: true
---
# Perf 100x

## Ambitious Target

Make the target path **100x faster**, or slash cold-start time and transitive dependency/bundle bloat by **80%**. Do not settle for timid micro-tweaks if a fundamentally better algorithm, data layout, concurrency model, I/O elimination, or dependency removal unlocks an order-of-magnitude gain. Brainstorm freely; you are not constrained to a fixed optimization playbook.

## Safety and Empirical Guardrails

1. **Yardstick before edits**: Establish a real, reproducible baseline measurement before changing a single line of code. If no benchmark exists, build one first.
2. **Zero correctness regression**: Preserve all observable behavior, error handling, and test assertions. Never return cached/empty shortcuts or weaken tests to chase speed.
3. **Iterate with rollback**: After each optimization hypothesis, re-run the correctness suite and benchmark. If output correctness fails or performance regresses, revert immediately before trying the next hypothesis.
4. **Physical-limit exit**: Stop iterating once the target (100x / 80%) is reached OR profiler evidence proves the path is bounded by an irreducible physical limit (disk/network bandwidth, external RPC, or Amdahl ceiling); report that limit explicitly.
5. **Empirical proof**: Vet every reported speedup or size reduction through `benchmark-checklist`, and run `blast-radius` on the final diff to verify downstream safety.

## Execution Mode

Run as a standalone empirical loop. Propose escalating into `eng-flow` L-tier only if the breakthrough requires a multi-session, cross-module rewrite.
