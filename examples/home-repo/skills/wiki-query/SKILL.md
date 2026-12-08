---
name: wiki-query
description: Answer questions from the company Markdown wiki by navigating index.md, combining with vector search results and citing wiki page paths. Use for any question about internal knowledge, systems, processes or decisions.
metadata:
  owner: ai-platform
  version: "1.0"
---

# Wiki Query

## Steps
1. Read `wiki/index.md`; pick up to ~5 candidate pages by title/summary.
2. Run a knowledge search with the user's question (hybrid vector + keyword) for additional candidates.
3. Read candidate pages; follow `相關頁面` links one hop if needed.
4. Answer concisely. Structure: direct answer first, then details, then `### 來源` list of page paths.
5. If pages cite raw sources and the user asks for evidence, quote the raw file (path under raw/).

## Rules
- Cite only pages you actually read.
- No answer in the wiki → say so and suggest what knowledge to ingest. Do not guess.
- Surface `⚠️ Conflict` blocks instead of picking a side.
- If the answer is valuable and missing as a page, suggest the user "file it back" via the wiki-ingest agent.
