---
name: in-your-own-words
description: "Restate the user's goals, underlying problem, and key assumptions in plain language and pause for confirmation before starting work. Use when invoking /in-your-own-words or when confirming shared understanding before coding. Do not use for full engineering workflow routing (use eng-flow) or multi-round design interviews (use grill-me). （如复述需求目标、确认理解一致）"
---
# In Your Own Words

Before writing code or editing files, restate the user's intent in 3 to 5 concrete, jargon-free sentences covering:

1. **Goal**: What outcome the user wants to achieve.
2. **Underlying problem**: Why the current state falls short.
3. **Key assumptions and boundaries**: What is in scope, what is out of scope, and any non-obvious assumption being made.

**Hard stop gate**: Stop immediately after restating and wait for the user to confirm or correct the summary before editing files or writing code (unless invoked inside `eng-flow` S-tier where the user already explicitly approved immediate execution).
