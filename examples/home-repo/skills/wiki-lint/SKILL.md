---
name: wiki-lint
description: Health-check a Markdown LLM wiki for broken links, orphan pages, index drift, missing frontmatter, duplicates and unresolved contradictions, fix mechanical issues and produce a lint report. Use after compiling the wiki or on a periodic schedule.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Wiki Lint

## Checks
| Check | How | Auto-fix? |
|---|---|---|
| Broken internal links | grep `](` in wiki/**/*.md, verify the target exists | Yes, if the intended target is obvious |
| Index drift | every page under wiki/ (except index.md, log.md) appears exactly once in index.md | Yes |
| Orphans | pages with no inbound link besides index.md | Add a link from the most related page |
| Frontmatter | title, type, sources, updated present | Yes |
| Duplicates | same entity under two slugs / aliases | No — report, propose merge |
| Contradictions | `⚠️ Conflict` blocks, or claims that disagree across pages | No — report |
| Stale claims | newer source contradicts older page text without a Conflict block | Add Conflict block, report |
| Gaps | concepts mentioned often but lacking a page | No — suggest |

## Report format
```markdown
## Wiki lint report
### ✅ Fixed
- ...
### ⚠️ Needs human decision
- ...
### 💡 Suggestions
- ...
```
Finally append `## [YYYY-MM-DD] lint | <n fixed, m open>` to wiki/log.md.
