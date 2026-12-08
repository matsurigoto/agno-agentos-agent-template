---
name: wiki-compile
description: Compile raw source files into an interlinked Markdown wiki (source summaries, entity and concept pages, index.md, log.md) following the Karpathy LLM Wiki pattern. Use when integrating new raw sources into wiki/ pages.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Wiki Compile

Pattern: the LLM incrementally builds and maintains a persistent wiki that sits between the raw sources and the
reader. Knowledge is compiled once and kept current — not re-derived on every question.

## Layout
```
raw/                      immutable sources (never modify)
wiki/index.md             catalog: one line per page "- [Title](path) — one-line summary", grouped by category
wiki/log.md               append-only chronological log
wiki/sources/<slug>.md    one summary page per raw source
wiki/entities/<slug>.md   systems, services, teams, products, people (roles only)
wiki/concepts/<slug>.md   ideas, processes, policies, terms
```

## For each pending raw file
1. Read it fully.
2. Write `wiki/sources/<same-slug>.md` using `references/page-template.md` (type: source). Key points, decisions, numbers.
3. Identify entities and concepts mentioned. For each:
   - `grep` wiki/ and check index.md for an existing page (also check aliases).
   - Update the existing page: merge new facts into the right section, add the source to `sources:`, bump `updated:`.
   - Create a new page only for things that are likely to be referenced again.
4. Cross-link with relative Markdown links (`[Rate limiting](../concepts/rate-limiting.md)`). Every new page must be
   linked from at least one other page and from index.md.
5. Contradictions: never silently overwrite. Add
   `> ⚠️ Conflict: <claim A> (source X) vs <claim B> (source Y)` and keep both.
6. Append to `wiki/log.md`: `## [YYYY-MM-DD] ingest | <source title>` + bullet list of pages touched.

## Style
- Pages are written in Traditional Chinese; slugs/file names in English kebab-case.
- Prefer facts with attribution over prose. Each factual paragraph ends with `（來源：raw/...）`.
- Keep pages focused (< ~400 lines). Split when they grow.
