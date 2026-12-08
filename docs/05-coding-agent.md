# 05 Coding Agent

檔案：`agents/coding.py`、home repo `agents/coding/AGENTS.md`、skills `code-change` / `code-review` / `test-runner` / `ado-pull-request`。

## 1. 運作方式

1. 每個 session 一個 workspace：`$WORKSPACE_ROOT/coding/<session_id>/`（Agno 以 `callable_tools_cache_key` 依 session 快取工具）。
2. 工具：
   - `AzureDevOpsTools`：`list_repositories`、`clone_repository`、`checkout_pull_request`、`get_pull_request`、
     `create_branch`、`commit_and_push`、`create_pull_request`、`comment_on_pull_request`。
   - `CodingTools`（Agno 內建）：`read_file`、`edit_file`、`write_file`、`grep`、`find`、`ls`、`run_shell`，限制在 workspace 內。
   - Skills 工具：`get_skill_instructions`、`get_skill_reference`、`get_skill_script`。
3. repo clone 在 workspace **根目錄**（`run_shell` 不經 shell 執行、不能 `cd`，所以指令都在 repo 根目錄跑）。
4. 只能 push 到 `agent/` 開頭的分支、不能寫預設分支；PR 預設為 draft。
5. `git push` 只能透過 `commit_and_push`：PAT 以 `http.extraHeader` 逐次傳入，不寫入 `.git/config`，因此 `run_shell git push` 會失敗（刻意設計）。

## 2. 使用

UI（os.agno.com 或內部前端）選擇 **Coding Agent**：

> repo: backend
> 需求：新增 `GET /healthz`，回傳 `{"status":"ok","version":<git sha>}`，並加上測試。AB#1234

API：
```powershell
curl -X POST http://localhost:8000/agents/coding-agent/runs `
  -F "message=repo: backend`n需求：新增 GET /healthz ..." -F "stream=false" -F "session_id=feat-healthz"
```
同一 `session_id` 可繼續對話修改（「把 version 改成讀環境變數」），agent 會在同一 workspace / 分支上追加 commit。

## 3. 客製

| 需求 | 改哪裡 |
|---|---|
| 新 code repo | home repo `config/repos.yaml` 新增 alias，並加入 `config/agents.yaml` 的 `coding.repos` |
| 公司 coding 規範 | home repo `skills/code-change/SKILL.md`（或新增語言專屬 skill，如 `dotnet-conventions`） |
| 允許更多指令 | `core/agent_factory.py` 的 `EXTRA_ALLOWED_COMMANDS`（並確認 Docker image 有安裝該工具） |
| 換模型 | `config/agents.yaml` 的 `model`（重啟生效） |
| PR 直接 ready（非 draft） | `AzureDevOpsTools(..., draft_pull_requests=False)`（不建議） |
| 語言工具鏈（Node、.NET、Java） | Dockerfile 安裝，或為不同語言建立不同 image / 部署 |

## 4. 已知限制
- 一個 session 只能處理一個 repo（跨 repo 變更請開多個 session 或寫 workflow）。
- 測試在 AgentOS container 內執行，需要外部服務（DB、Redis）的整合測試要另外提供，或交給 Azure Pipeline。
- workspace 不會自動刪除：排程呼叫 `POST /admin/workspaces/cleanup`（預設刪除 24 小時前的 workspace）。
