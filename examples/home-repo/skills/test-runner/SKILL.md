---
name: test-runner
description: Run a repository's setup, lint and test commands, triage failures (product bug vs test bug vs environment) and write a structured test report. Use when testing a repo, a branch or a pull request.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Test Runner

## Commands
Use `setup_command`, `lint_command`, `test_command` from `list_repositories`. If missing, detect:
see `references/detect-commands.md`. `run_shell` runs in the repo root without a shell, so no `&&`, pipes or `cd`;
run one command per call.

## Triage each failure
| Category | Signals |
|---|---|
| Product bug | assertion on business logic fails, regression vs default branch |
| Test bug | wrong expectation, brittle fixture, order dependence |
| Environment | ImportError / missing tool / network / timeout; re-run once to detect flakiness |

To check for regressions, compare with the default branch when practical (`git stash` is not needed — clone
state is disposable; use `git checkout <default>` then re-run the failing test only).

## Report (used as PR comment)
```markdown
## 🧪 Test report — <repo>@<branch or PR>
**Result:** ✅ passed / ❌ failed — <passed>/<total>, lint: ✅/❌
### Failures
| Test | Category | Root cause (1 line) | Suggested fix |
|---|---|---|---|
### Notes
- coverage / flaky / skipped tests
```
Truncate logs: quote only the key 5–15 lines per failure.
