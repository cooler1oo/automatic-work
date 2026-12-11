# Blinded Ablation Protocol for Surviving Prose

Run this protocol in Step 3 of `no-prose` whenever substantial surviving prose remains after Step 2.

## Setup

1. Pick 1 or 2 representative real tasks from the repository with an objective rubric and automated probe/stress tests.
2. Pre-register the prune rule before running (for example: drop the larger text set unless its median beats the smaller set by at least 2 points with zero probe regressions).

## Execution

3. Run 3 fresh isolated replicates per condition on clean commits that differ only in the text under test:
   - **Condition A**: full current instructions and docs.
   - **Condition B**: domain-only instructions.
   - **Condition C**: minimal root instructions only (zero extra docs).

## Audit and Blinded Grading

4. Audit every raw transcript for actual file opens vs. files merely present in the system prompt, and flag any cross-condition leak or contamination.
5. Grade blinded diffs and built artifacts only (strip branch names, commit SHAs, and notes) using automated probe tests plus an independent judge model with counterbalanced order.
6. If any leak or blinding defect is found, mark the run invalid and repeat before making any deletion decision.
