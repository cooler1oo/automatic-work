# Baseline-First TDD for Skills

Adapted from Superpowers `writing-skills` (RED-GREEN-REFACTOR) for this Harness.

## Core Rule

Observe the agent failing without the skill before writing instructions. If the baseline already passes reliably, do not create a skill.

## Differentiate by Skill Type

Choose the test method to match what the skill actually does:

- **Discipline-enforcing skills** (rules, gates, mandatory checklists): Test with adversarial pressure scenarios combining time pressure, sunk cost, or ambiguity. Record verbatim rationalizations in the baseline run, then write explicit counters and red flags.
- **Technique or workflow skills** (multi-step procedures, scripts): Test with realistic application and edge-case scenarios. Measure step adherence and output correctness.
- **Reference skills** (API docs, schemas, conventions): Test retrieval accuracy, coverage, and correct application. Do not force artificial pressure tests on reference docs.

## Match the Form to the Failure

| Baseline failure | Right instruction form | Avoid |
| --- | --- | --- |
| Skips a rule under pressure | Hard rule + rationalization counter + red flags | Soft hints ("consider", "prefer") |
| Complies but wrong output shape | Positive recipe or exact output contract | Long prohibition lists ("don't X") |
| Omits a required field or step | Structural REQUIRED slot in template | Buried prose reminders |
| Conditional behavior | Explicit observable predicate ("if X exists, run Y") | Unconditional rule with vague exceptions |

## RED-GREEN-REFACTOR Loop

1. **RED (Baseline)**: Run isolated subagent (`invoke_subagent`) on target tasks WITHOUT the skill. Record exact failures, omissions, and rationalizations.
2. **GREEN (Minimal Skill)**: Write only the minimal instructions, scripts, or references needed to fix observed baseline failures. Re-run the same tasks WITH the skill.
3. **REFACTOR (Harden)**: Close newly observed loopholes, remove non-discriminating fluff, and hand off to `skill-optimizer` for independent Review and Eval.
