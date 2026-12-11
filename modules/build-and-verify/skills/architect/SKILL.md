---
name: architect
description: "Trace touched systems, compare two distinct structural designs (data shapes, types, signatures, and module boundaries), and lock the winning contract before writing implementation code. Use when invoking /architect, designing non-trivial cross-boundary changes, or choosing module interfaces before coding. Do not use for full repo debt scans (use improve-codebase-architecture) or writing code directly (use implement). （如设计跨模块接口、锁定数据结构与函数签名）"
---
# Architect

Before writing implementation code across function or module boundaries:

1. **Trace dependencies**: Inspect every module, state owner, and external boundary the change touches.
2. **Sketch two distinct shapes**: Propose two genuinely different designs specifying core data structures, types, signatures, and module boundaries.
3. **Select by explicit criteria**: Pick the shape where:
   - Each piece of state has one clear owner.
   - Each task has one canonical way to do it.
   - Callers need to know the least.
   - Illegal states are unrepresentable in the type system wherever practical.
4. **Resolve empirical forks safely**: For a large or contested design, run 2 to 3 minimal competing prototypes in an isolated temporary directory (or via `prototype`), compare them empirically, and delete the throwaway prototypes after selection.
5. **Lock contract before coding**: Present the chosen types, signatures, and module boundaries clearly. Confirm or lock the contract before implementation begins; redesign instead of patching if workarounds repeat.
