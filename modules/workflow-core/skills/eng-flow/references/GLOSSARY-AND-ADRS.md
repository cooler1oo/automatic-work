# Eng Flow Glossary and Architectural Decision Records

## Canonical Glossary

- **Tier (S / M / L)**: Execution route matched to task scope and risk, eliminating one-size-fits-all waterfall ceremony.
- **Empirical Gate**: Runnable, falsifiable proof (test suite, CLI run, `blast-radius` execution, `benchmark-checklist` measurement, or `skill-optimizer` eval) required before declaring any step done.
- **Yardstick**: An objective, automated baseline or behavioral test harness established *before* executing an ambitious optimization or deletion so the agent optimizes against reality instead of gaming metrics or stopping early.
- **User-Advocate Subagent**: A fresh-context subagent acting strictly from the perspective of a non-technical end user/consumer to settle routine UX and gray-area decisions and reject engineer-centric traps.
- **In-Place Fix**: Resolving P0/P1 findings directly on the active branch with a regression/property test and re-verification, without restarting the full design waterfall.
- **Attack the Premise (Circuit Breaker)**: Stopping patch loops after 2 consecutive failures on the same gate (or upon hitting a broken ADR/interface assumption) to empirically test the underlying premise before redesigning.
- **Phase-Boundary Handoff**: Intentionally starting a fresh session via `handoff` when switching major engineering phases to keep full model reasoning capacity and avoid long-context degradation.
- **Skill Engineering Track**: The standalone 7-phase lifecycle (`skill-engineering` coordinating `skill-creator` and `skill-optimizer`) for authoring, auditing, empirically evaluating, and gating Agent Skills outside S/M/L code-repo tiers.
- **Author != Auditor**: Separation of concerns where `skill-creator` drafts/edits and `skill-optimizer` independently scores static rubrics (Review) and runs empirical A/B + natural-trigger probes (Eval).
- **Four-Bucket Triage (A/B/C/D)**: `skill-optimizer` diagnostic classification for eval criteria: Bucket A (working well >= 80% and beats baseline), Bucket B (skill gap < 80%), Bucket C (redundant: baseline already >= 80%), Bucket D (regression: with-skill < baseline, highest-priority fix).

## Architectural Decision Records

### ADR-001: Single Source of Truth in `eng-flow` Skill Over Declarative Memory

- **Context**: Maintaining full multi-step workflows in persistent declarative memory caused drift, bloat, and conflicts with installed skills.
- **Decision**: Consolidate all workflow routing, gates, and role charters into the `eng-flow` skill; shrink `workflows/project_workflow` memory to a minimal session-start pointer.
- **Trade-off**: Workflow updates happen via explicit skill updates rather than casual memory edits, gaining strict versioning and lower always-on prompt noise.

### ADR-002: Replace Mandatory 3-Round Adversarial Review and Repo-Wide Architecture Scans With Targeted Empirical Gates

- **Context**: Running repo-wide `improve-codebase-architecture` and 3-round adversarial reviews on every PR created scope creep, false-positive nitpicks, and multi-round waterfall rework.
- **Decision**: Default verification uses real command proofs + `blast-radius` + single-pass two-axis `code-review` (P0/P1 blocking only) + User-Advocate acceptance. Retain `improve-codebase-architecture` for dedicated milestone/pre-L-tier windows and 1-round evidence-backed adversarial review for high-risk L-tier changes or explicit requests.
- **Trade-off**: Slightly less exhaustive speculative commentary per routine PR in exchange for order-of-magnitude velocity gains and higher signal-to-noise defect detection.

### ADR-003: Stratify High-Ambition Prompts Into 4 Path-Free Standalone Skills

- **Context**: Bundling 9 ambitious ("delusional") goals into one skill dilutes focus, while prescribing rigid step-by-step paths destroys the lateral brainstorming that makes ambitious prompts work.
- **Decision**: Split into 4 specialized skills (`perf-100x`, `cut-half`, `prove-invariants`, `harden-tests`) alongside `no-prose`, specifying only the extreme target, concise safety/yardstick guardrails, and empirical proof requirement.
- **Trade-off**: Requires picking the right specialized skill (4 extra slots) in exchange for sharp domain alignment and unconstrained solution exploration.

### ADR-004: Selective Automation Preserving Full Product Grilling, Clean Handoffs, and Real-Machine Testing

- **Context**: Over-automating can either cut corners on product clarity/real-machine verification or force long degraded sessions.
- **Decision**: Eliminate low-value engineering pauses (`to-spec` seam check, `to-tickets` granularity quiz) and delegate routine UX/gray-area calls to the User-Advocate subagent, while strictly preserving full `grill-with-docs` for product intent/new features, clean phase-boundary `handoff`, and full Windows real-machine verification.
- **Trade-off**: Retains deliberate human touchpoints where leverage is highest while removing mechanical friction everywhere else.

### ADR-005: Internalize `skill-engineering` as a Parallel Standalone Track Alongside `perf-100x`

- **Context**: Newly introduced `skill-engineering`, `skill-creator`, and `skill-optimizer` provide an empirical 7-phase lifecycle (no-skill baseline, static rubric review >= 85/100, Experiment A/B eval, 4-bucket triage, and hard release blocking) for Agent Skills, which differs structurally from code-repository S/M/L tiers.
- **Decision**: Route all skill authoring, auditing, benchmarking, and release tasks through the standalone Skill Engineering track inside `eng-flow` (on par with `perf-100x`), enforcing `Author != Auditor`, `Review != Eval`, and hard release gating.
- **Trade-off**: Adds empirical eval latency when creating or revising skills in exchange for preventing redundant prose, trigger misfires, and skill regressions.
