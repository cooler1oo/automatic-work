---
name: reframe
description: "Teach expert terminology for what the user is building, map analogous solutions from neighboring fields, surface unmentioned concerns, and rewrite the problem statement with precise vocabulary. Use when invoking /reframe or when the user lacks the right terms to describe a concept or problem. Do not use to deepen an already well-named task into a prompt (use sharpen) or to run a requirements interview (use grill-me). （如重构模糊概念、换专业视角定义问题）"
---
# Reframe

Teach the user the expert words for what they are building. Start from their own files, code, and description, not a summary.

If the user's description could name more than one problem, first list the 2 or 3 problems it could be, each with the one term that names it and the sign that tells it apart from the others. Then teach the words for the most likely one and state why it was chosen.

1. Give 8 to 12 terms, ranked by how much each changes what gets built. For each term, provide:
   - the word and its meaning in one plain sentence;
   - the part of the user's description it names;
   - one real project, paper, or system that uses the term that way (with a link verified via live search or fetched source);
   - what the term lets the user ask an agent for.
2. Pick 2 or 3 neighboring fields that solved the same shape of problem under other names. For each, state what carries over, where the analogy breaks, and which terms come back.
3. Name what the user did not mention but should care about.
4. Rewrite the user's description using the new vocabulary.

Verify every citation via live search or primary source before including it; cut any citation or link that cannot be confirmed. No padding.
