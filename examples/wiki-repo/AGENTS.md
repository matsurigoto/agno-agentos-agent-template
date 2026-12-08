# Wiki Schema（給 LLM 與人類的規則）

這個 repo 是公司的 LLM Wiki（Karpathy LLM Wiki 模式）。

- `raw/`：不可變的原始資料。只能新增，不能修改（更正請新增檔案並用 `supersedes:`）。由 wiki-ingest agent 寫入。
- `wiki/`：由 LLM 維護的頁面。由 `wiki-compile` workflow 寫入，人類透過 PR 審核。
  - `wiki/index.md`：所有頁面的目錄。
  - `wiki/log.md`：時間序紀錄（append-only）。
  - `wiki/sources/`、`wiki/entities/`、`wiki/concepts/`。
  - `wiki/.compiled.json`：已編譯的 raw 檔清單（workflow 自動維護，請勿手改）。
- 所有變更都走 PR；合併後由 pipeline 呼叫 `POST /admin/wiki/reindex` 更新 pgvector 索引。
