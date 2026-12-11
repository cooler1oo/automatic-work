---
name: harden-tests
description: "Turn historical bug classes into property tests, replace fragile mocks with fast deterministic boundary harnesses, and prove crash-recovery and idempotency under fault injection. Use when invoking /harden-tests, adding property-based tests, eliminating brittle mocks, or hardening crash and retry resilience. Do not use for static type-level invariant redesign (use prove-invariants)."
disable-model-invocation: true
---
# Harden Tests

## Ambitious Target

Build an unbreakable verification net: **turn every historical bug class into a property test**, **replace fragile mocks with fast, deterministic real-boundary harnesses**, and **assume the process can be killed or fail at any single side-effecting step** until atomic recovery and idempotency are proven. Explore freely using git history, fuzzing/property testing, in-memory fakes, or crash/fault injection.

## Safety and Empirical Guardrails

1. **Prove tests catch real faults**: Empirically verify that every new property, boundary, or fault-injection test fails against the broken behavior (or injected fault) and passes on the fixed code. Never write tests that mirror implementation details or assert mock-returned-mock.
2. **Fix bugs without weakening coverage**: Keep all valid existing assertions intact. When hardening exposes a real production bug, fix it in place and run `blast-radius` on the production diff.
3. **Fast and deterministic harnesses**: Avoid flaky sleeps, live network calls, or machine-dependent timing assumptions in unit/integration harnesses.
4. **Empirical determinism gate**: Run the full hardened test suite for at least 3 consecutive runs with 0 flakes and paste observed pass/fail outputs.

## Execution Mode

Run as a standalone empirical loop. Propose escalating into `eng-flow` L-tier only if uncovered crash/atomicity bugs require redesigning a multi-module persistence or update protocol.
