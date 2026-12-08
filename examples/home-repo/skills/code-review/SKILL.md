---
name: code-review
description: Checklist for reviewing a code diff for correctness, security, tests and maintainability. Use to self-review before opening a PR or when asked to review a PR.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Code Review Checklist

Report only real problems (bugs, security, data loss, missing tests). Skip style nitpicks a linter would catch.

1. **Correctness** — edge cases (null/empty, boundaries, concurrency, time zones), error handling, behaviour changes for existing callers.
2. **Security** — input validation, injection (SQL/shell/path), authz checks, secrets in code or logs, unsafe deserialisation.
3. **Tests** — new behaviour covered; tests would fail without the change; no flaky sleeps.
4. **Data** — migrations reversible, no destructive changes without backup plan.
5. **Scope** — no unrelated changes, no debug leftovers, no commented-out code.
6. **Docs** — public API / config changes documented.

Output format per finding: `file:line — severity (high/medium/low) — problem — suggested fix`.
