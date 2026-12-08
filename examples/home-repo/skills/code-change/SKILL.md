---
name: code-change
description: Safe, minimal, test-backed process for implementing a feature or bug fix in an existing code repository. Use whenever modifying source code in a cloned repo.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Code Change

## Before editing
- Read README, CONTRIBUTING, AGENTS.md / CLAUDE.md / .github/copilot-instructions.md if present — repo rules win.
- Locate the code with `grep` / `find`; read callers and existing tests of anything you change.
- Write a 3–6 bullet plan: files to change, tests to add, commands to verify.

## While editing
- Make the smallest complete change. Follow existing style, naming and patterns.
- Prefer `edit_file` over rewriting whole files.
- No new dependencies unless required; if required, explain in the PR.
- Never commit secrets, generated artefacts, or large binaries.
- Keep comments rare and useful; code comments in English.

## Verify
- Run the repo's `lint_command` and `test_command` (see `list_repositories`).
- Add tests that fail without the change.
- `git diff` and review it against the `code-review` checklist before committing.

## Commit
- Conventional commits: `feat(scope): ...`, `fix(scope): ...`, `test: ...`, `refactor: ...`.
