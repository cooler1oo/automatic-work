---
name: benchmark-checklist
description: "Vet performance measurements across 7 empirical checks (limiter, production tuning, physical limits, error verification, alternating repeatability, end-to-end impact, and proof work actually ran) before reporting a speedup or regression. Use when invoking /benchmark-checklist, auditing a benchmark claim, or comparing runtime options. Do not use for writing optimization code from scratch (use perf-100x). （如做性能基准测试与数据验证）"
---
# Benchmark Checklist

Run this checklist whenever producing or vetting a performance number: a before/after speedup, a regression claim, or a library/config comparison. Answer each check with evidence from real runs, never guesses from reading code.

For a quick ballpark, one run is acceptable only if checks 4 and 7 are still verified and the result is explicitly labeled as a single run. A choice between competing options is never a ballpark.

## Before Running

- Write down the exact claim to verify (e.g., "export is 30% faster at p50 on the 60k-row dataset").
- Read the measurement script and note what it times, counts, and ignores.
- Check machine load; if background noise exists, interleave A/B runs so both sides see the same noise, and report it.

## The 7 Empirical Checks

1. **Why not double? (Name the limiter)**: Profile in a separate un-reported run (`perf`, `py-spy`, CPU profiler, I/O wait, syscall counts) and map the hotspot to source. Watch the load generator too.
2. **Was it tuned?**: Run every side as production runs it (release builds, production flags, batching, pools, realistic warm/cold caches, identical data). Never compare an untuned default against a tuned candidate.
3. **Did it break physical limits?**: Check arithmetic against disk/network bandwidth, CPU cores, and Amdahl's law. Removing a 10% step cannot speed up the whole run by more than ~11%; anything higher measured a cache, no-op, or bug.
4. **Did it error?**: Count failures and verify output correctness, not just exit code or speed. Fast rejections and silent empty outputs fake speedups.
5. **Does it reproduce?**: Run at least 5 alternating trials per side (A, B, A, B, ...) and report median plus range. A delta smaller than run-to-run variance is no measurable difference.
6. **Does it matter end-to-end?**: Place any micro-benchmark next to the full user-facing path with realistic data size and concurrency, reporting its share of the whole.
7. **Did the work even happen?**: Confirm work ran inside the timed region (no un-iterated generators, un-awaited promises, dead-code elimination by JIT, or silent timeouts).

## Report

- Lead with the verdict: `faster`, `slower`, `no measurable difference`, or `inconclusive`.
- State the number with unit, run count, median and range, and named limiter.
- Mark `inconclusive` whenever the limiter is unnamed, a side was untuned, or checks 4 and 7 were skipped.
