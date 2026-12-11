# Unified Tracker Routing Policy (Single Source of Truth)

This policy governs issue tracker resolution across `wayfinder`, `to-spec`, `to-tickets`, and `implement-spec`. All four skills MUST follow the exact same precedence and stickiness rules so a project never splits across two different trackers mid-lifecycle.

## Resolution Precedence

Resolve the tracker in strict order:

1. **Repository-configured tracker**: If the repository explicitly configures an issue tracker (for example via repo tracker settings or prior onboarding), use that configured tracker.
2. **User-specified tracker for this task**: Otherwise, if the user explicitly specifies a tracker in the current task (for example "publish this spec to GitHub Issues" or "use Linear"), use the user-specified tracker.
3. **Default fallback (`local-markdown`)**: If no tracker is configured in the repository and the user did not explicitly specify one, use the `local-markdown` tracker (`.scratch/<feature-slug>/spec.md` and `.scratch/<feature-slug>/issues/<NN>-<slug>.md` for specs/tickets, or local-markdown map/tickets for Wayfinder).

## Hard Anti-Drift Rules

- **MCP availability is NOT configuration**: Having GitHub MCP (or any other remote MCP) available in the Harness or working inside a GitHub repository does **NOT** mean GitHub Issue Tracker is configured. Never auto-switch from `local-markdown` to GitHub Issues merely because GitHub MCP is present.
- **Sticky project tracker**: Once a Map (`wayfinder`) or Spec (`to-spec`) is created on a tracker, every downstream stage (`to-spec`, `to-tickets`, `implement-spec`) MUST continue using that same tracker.
- **No silent failover on transient outage**: If the selected remote tracker is temporarily unavailable (auth error, rate limit, network outage, MCP down), **BLOCK and report the outage** rather than silently switching to `local-markdown` or another backend.
- **Explicit migration only**: If switching trackers is genuinely required mid-project, obtain explicit user approval and record a migration note mapping old IDs, new IDs, and blocking dependency edges so traceability is preserved.
- **Remote onboarding**: Recommend `/setup-matt-pocock-skills` only when the user explicitly asks to configure a remote issue tracker.
