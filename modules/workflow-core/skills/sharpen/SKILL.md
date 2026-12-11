---
name: sharpen
description: "Deepen a shallow task by identifying expert practices, raw primary materials, concrete methods, and external verification criteria, then rewrite the prompt without executing it. Use when invoking /sharpen or when a prompt or plan feels generic and needs expert depth before execution. Do not use when the user lacks terminology for a concept (use reframe) or wants an interactive design interview (use grill-me). （如打磨提示词、收紧模糊需求）"
---
# Sharpen

Make the user's task deeper, not bigger. Do not execute the task itself.

Before rewriting the prompt, output four concrete sections:

1. **Expert gap**: State what a top professional in this field would do here that the user is not asking for.
2. **Rawest primary material**: Name the rawest primary data, source code, logs, or specs they would start from instead of digested summaries.
3. **Specific methods and tools**: Name the exact methods, protocols, and tools they would run.
4. **External verification**: State what external check (other than the agent or the user) proves the result is right.

Then rewrite the prompt to ask for exactly that:

- Instruct the executing agent to prototype any technical choice an experiment can settle and recommend an option based on observed data.
- Leave product or preference choices that no experiment can settle explicitly for the user to decide.
- Stop after delivering the rewritten prompt; wait for user confirmation before running the task.
