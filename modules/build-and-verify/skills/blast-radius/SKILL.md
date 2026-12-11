---
name: blast-radius
description: "Identify downstream breakage beyond a git diff (transitive callers, wire formats, lifecycle order, configs) and prove the core safety fact by running real code. Use when invoking /blast-radius, asking what a change could break, or running pre-PR and pre-merge safety verification. Do not use for coding-standards or spec-compliance diff reviews (use code-review). （如评估改动影响面、验证回归风险）"
---
# Blast Radius

Find what a change breaks somewhere else, before it ships. Listing callers via grep is not the job; the job is the breakage grep will not show you.

## Do Not Trust Your Own Writeup

A blast-radius writeup that sounds right is worthless on its own. Find the one or two facts the change's safety depends on and prove them by running real code.

### Proof Ladder

Push each core safety fact as far down this ladder as is cheap, and state explicitly where it stopped:

1. You said so (worthless on its own).
2. You pointed at the line (`file:line` or library source).
3. You walked the failure path step by step and showed the bad case cannot reach.
4. You ran it: a script or test that calls the real code and fails loud if you are wrong.
5. You reproduced or verified it in the running app.

## Steps

1. Read the full diff, symbols added/changed/deleted, and behavioral deltas not spelled out in the diff.
2. Identify the one or two core facts the change is safe because of.
3. Inspect where grep stops: pinned library source, teardown/lifecycle order, JSON/wire formats, DB columns, config files, feature flags, cross-process readers, and callers up to three hops downstream.
4. Separate confirmed risks from cleared checks with real likelihood, impact, and `file:line`. Never fabricate a caller or API.
5. Prove the core safety fact by running real code or a targeted test, and paste the observed result (or explicitly mark `unproven`).

## Report Format

- **What it does**: behavioral delta, including non-obvious effects.
- **Core safety fact**: claim, Proof Ladder rung reached, and observed empirical output (or `unproven`).
- **Confirmed risks**: breakage mechanism, `file:line`, likelihood/impact, and repro or check.
- **Cleared**: what was checked and why it is safe.
- **Before merge**: the cheapest concrete test or repro that catches any remaining real bug.
