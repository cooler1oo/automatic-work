# Fowler Code Smell Baseline (Refactoring, Ch. 3)

Read this file in Step 3 of `code-review` and pass it to the Standards subagent.

- **Mysterious Name**: A function, variable, or type whose name does not reveal what it does or holds -> rename it; if no honest name exists, the design is murky.
- **Duplicated Code**: The same logic shape appears in multiple hunks or files in the diff -> extract the shared shape and call it from both sites.
- **Feature Envy**: A method reaches into another object's data more than its own -> move the method onto the data it envies.
- **Data Clumps**: The same group of fields or parameters travels together repeatedly -> bundle them into one dedicated type.
- **Primitive Obsession**: A primitive or string stands in for a domain concept -> introduce a small domain type.
- **Repeated Switches**: The same `switch`/`if`-cascade on one type recurs across the diff -> replace with polymorphism or a shared map.
- **Shotgun Surgery**: One logical change forces scattered edits across many files -> gather co-changing logic into one module.
- **Divergent Change**: One file or module changes for several unrelated reasons -> split so each module changes for one reason.
- **Speculative Generality**: Abstractions, parameters, or hooks added for needs not in the spec -> delete and inline until a real need appears.
- **Message Chains**: Long `a.b().c().d()` chains that couple callers to internal navigation -> hide the walk behind one method on the first object.
- **Middle Man**: A class or function that mostly delegates onward -> remove it and call the real target directly.
- **Refused Bequest**: A subclass or implementer ignores or overrides most inherited behavior -> replace inheritance with composition.
