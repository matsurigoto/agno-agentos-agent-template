---
name: ado-pull-request
description: Conventions for branches, commits, pull request titles/descriptions and PR comments on Azure DevOps when using the azure_devops toolkit. Use before creating a branch, committing or opening/commenting on a PR.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Azure DevOps PR conventions

## Tool order
`clone_repository` → `create_branch` → (edit files) → `commit_and_push` → `create_pull_request` → (optional) `comment_on_pull_request`.

## Branch
`agent/<kind>-<short-kebab-summary>` e.g. `agent/fix-login-timeout`. Max 60 chars. The toolkit rejects branches outside `agent/`.

## Title
Conventional style, English, ≤ 72 chars: `fix(auth): handle expired refresh token`.

## Description template
```markdown
## 需求
<what was requested, link to work item if given: AB#1234>

## 變更摘要
- ...

## 驗證
- `pytest -q` ✅ 42 passed
- ...

## 風險 / 待確認
- ...

---
🤖 Created by <agent name> on Agno AgentOS. Please review before merging.
```

## Rules
- PRs are created as **draft**; humans publish and merge.
- Link Azure Boards work items with `AB#<id>` when the user mentions one.
- Never push to or target a branch other than the repo default unless the user explicitly asks.
