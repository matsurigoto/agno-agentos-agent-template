---
name: wiki-ingest
description: Store new knowledge as an immutable raw source file in the company wiki repo (raw/ folder) with standard frontmatter, then open a PR. Use when a user wants to add, record or upload knowledge to the wiki.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Wiki Ingest

Raw sources are the source of truth. They are **never edited** after being merged.

## File naming
`raw/<YYYY-MM-DD>-<slug>.md` — `slug` is lowercase kebab-case English, max 60 chars.
If the file exists, append `-2`, `-3`, ...

## File format
```markdown
---
title: <human readable title>
source: <person / system / URL>
captured_at: <YYYY-MM-DD>
tags: [tag1, tag2]
confidentiality: internal   # public | internal | confidential (restricted is NOT allowed)
supersedes: raw/<older-file>.md   # optional, for corrections
---

<original content, verbatim. Only fix obvious formatting (headings, lists, code fences).>
```

## Rules
1. Keep the user's original wording. Do not summarise or interpret — compilation happens later.
2. Long inputs: split by topic into several files rather than one huge file.
3. Strip secrets (passwords, tokens, connection strings) and replace with `[REDACTED]`; tell the user.
4. Binary files (PDF, images) are not supported yet: ask the user for text or a link.
5. One PR per ingest request. Title: `ingest: <title>`. Description lists each new file and its source.
