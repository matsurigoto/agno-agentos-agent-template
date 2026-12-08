# 04 LLM Wiki（Ingest / Compile / Query）

參考 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) 模式：
LLM 不是每次查詢都從原始文件重新推導（傳統 RAG），而是**持續維護一份互相連結的 Markdown wiki**，知識編譯一次、持續更新。

## 1. 三層結構（wiki repo）

骨架見 [`examples/wiki-repo/`](../examples/wiki-repo)。

```
AGENTS.md            schema：wiki 的規則（給 LLM 與人類）
raw/                 原始資料（不可變，只新增）       ← wiki-ingest agent
wiki/index.md        所有頁面目錄                    ← wiki-compile workflow
wiki/log.md          時間序紀錄（append-only）
wiki/sources/        每份 raw 的摘要頁
wiki/entities/       系統、服務、團隊、產品…
wiki/concepts/       概念、流程、政策、名詞…
wiki/.compiled.json  已編譯的 raw 清單（workflow 自動維護）
```

在 Azure DevOps 建立 repo（例如 `Knowledge/company-wiki`）、放入骨架，並在 home repo `config/repos.yaml` 設定 alias `wiki`
（或以 `WIKI_REPO_ALIAS` 指定其他 alias）。

## 2. 流程

```mermaid
flowchart LR
  U[使用者] -->|貼上知識| I[wiki-ingest agent]
  I -->|draft PR: raw/*.md| R[(wiki repo)]
  R -->|人類合併| R
  T[手動 / 排程] --> C[wiki-compile workflow]
  C -->|prepare: 找出未編譯 raw| R
  C -->|compile agent: 寫/更新頁面| C
  C -->|lint agent: 連結/孤兒/衝突| C
  C -->|publish: draft PR + lint 報告| R
  R -->|合併後 pipeline| X[POST /admin/wiki/reindex]
  X --> PG[(pgvector wiki_pages)]
  Q[wiki-query agent] -->|index.md + 頁面| M[/wiki mirror/]
  Q -->|hybrid search| PG
```

| 元件 | 檔案 | Skills |
|---|---|---|
| `wiki-ingest` agent | `agents/wiki_ingest.py` | `wiki-ingest`, `ado-pull-request` |
| `wiki-compile` workflow | `workflows/wiki_compile.py`（內含 `wiki-compiler`、`wiki-linter` agent） | `wiki-compile`, `wiki-lint` |
| `wiki-query` agent | `agents/wiki_query.py` | `wiki-query` |

### Ingest
使用者在 UI 對 `wiki-ingest` 說「把以下會議紀錄收進 wiki：…」，agent 依 skill 產生
`raw/2026-03-01-arch-review.md`（含 frontmatter：title / source / captured_at / tags / confidentiality），開 draft PR。

### Compile（Workflow）
```powershell
curl -X POST http://localhost:8000/workflows/wiki-compile/runs -F "message=重點整理 API 相關內容" -F "stream=false"
```
1. `prepare`（函式）：clone wiki repo → 比對 `raw/` 與 `wiki/.compiled.json` → 沒有新資料就結束 → 建立 `agent/wiki-compile-<時間>` 分支。
2. `compile`（agent）：每份 raw 寫來源摘要頁、更新/新建 entity 與 concept 頁、更新 `index.md`、追加 `log.md`；衝突以 `⚠️ Conflict` 標示並保留兩邊。
3. `lint`（agent）：修正失效連結、index 漂移、孤兒頁、frontmatter；回報需要人工決定的項目。
4. `publish`（函式）：更新 manifest、commit、push、開 draft PR（描述附 lint 報告）。

> 注意：manifest 在 PR 合併後才進 `main`。前一個 compile PR 尚未合併時再次執行，會重複編譯同一批 raw——請先合併或關閉前一個 PR。

建議以 Azure Pipeline 排程（例如每天）呼叫上面的 API，或在 raw PR 合併時觸發。

### Query
`wiki-query` 讀取 wiki 預設分支的唯讀 mirror（`WIKI_MIRROR_DIR`，啟動時與 reindex 時更新），先看 `index.md` 再開頁面，
並用 pgvector hybrid search 補足；回答一定附來源頁路徑，wiki 沒有的就說沒有。

### Reindex
wiki PR 合併後（Azure Pipeline on `main`）：
```powershell
curl -X POST https://agentos.contoso.com/admin/wiki/reindex -H "X-Admin-Token: $env:ADMIN_TOKEN"
```
會 pull mirror 並把 `wiki/**/*.md` upsert 到 `wiki_pages` 向量表（metadata：`path`、`section`）。

## 3. 調整建議
- 頁面語言、分類（sources/entities/concepts 以外，如 `decisions/`、`runbooks/`）在 wiki repo `AGENTS.md` 與 `wiki-compile` skill 一起改。
- 大型 wiki：`index.md` 太長時改為分類 index（`wiki/concepts/index.md`…），並在 `wiki-query` skill 說明導覽方式。
- 想讓好的問答「回存」wiki：讓 `wiki-query` 建議使用者把答案交給 `wiki-ingest`（目前 query agent 為唯讀，刻意不給寫入權限）。
- embedder 維度改變（`config/models.yaml` 的 `embedder.dimensions`）需刪除 `wiki_pages` 表後重新 reindex。
