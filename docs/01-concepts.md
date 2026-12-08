# 01 概念與架構驗證

## 1. Agno AgentOS 是什麼

| 元件 | 說明 | 在本 repo |
|---|---|---|
| **Agent** | LLM + 指令 + tools + skills + knowledge + memory | `agents/*.py` |
| **Team** | 多個 agent 協作（leader 分派） | 目前未使用，可依需求加入 `AgentOS(teams=[...])` |
| **Workflow** | 確定性的步驟流程（`Step`、`Loop`、`Router`、`Parallel`、`Condition`），步驟可以是 agent 或 Python 函式 | `workflows/*.py` |
| **Skills** | Anthropic Agent Skills 格式（`SKILL.md` + `references/` + `scripts/`），agent 依需要用 `get_skill_instructions` 漸進載入 | home repo `skills/` |
| **Knowledge** | 向量檢索（本 repo 用 PgVector hybrid search） | `core/wiki.py` |
| **AgentOS** | 把以上註冊成 FastAPI 服務（REST、SSE streaming、session、memory、可選 MCP / A2A），資料存在你自己的 DB；可接 [os.agno.com](https://os.agno.com) Control Plane 管理 | `app/main.py` |

AgentOS 是 **runtime**：所有 agent 都在同一個 FastAPI 服務（container）內執行，`uvicorn app.main:app` 啟動。
新增 agent = 新增 Python 程式碼 + 重新打包部署；但 **skills 與 AGENTS.md 可以熱更新**（見下文）。

## 2. 你的規劃驗證

> 原始規劃：home repo 存放 agent 所需設定（skill 等）→ LLM Wiki Agent（輸入 / 編譯輸出 wiki / 查詢）、
> Coding Agent、Test Agent 從 home repo 取得 skill 與設定、從 code repo 下載程式碼進行工作，並打包進 AgentOS repo。

| 規劃 | 結論 | 說明 / 調整 |
|---|---|---|
| 用 home repo 集中放 skills 與設定 | ✅ 正確，且是推薦做法 | 業界稱為 agent "home" / config repo。本範本讓 home repo 管：全域與各 agent 的 `AGENTS.md`、`skills/`、`config/models.yaml`、`config/agents.yaml`、`config/repos.yaml`。 |
| Agent 直接「從 home repo 下載 skill」 | ⚠️ 需要自建 | Agno 只有 `LocalSkills`（本機資料夾），**沒有 git loader**。做法：AgentOS 啟動時 clone home repo，之後用 `POST /admin/home-repo/reload` 做 `git pull` + `Skills.reload()`（`core/home_repo.py`）。 |
| Agent 的指令放在 home repo | ✅（自建） | Agno 沒有讀檔指令的功能；本範本以 callable instructions 在**每次執行**讀 `AGENTS.md`，合併後 pull 即生效。 |
| 從 Azure DevOps code repo 下載程式碼、發 PR | ⚠️ 需要自建 | Agno 有 GitHub/GitLab 工具但**沒有 Azure DevOps toolkit**。本範本提供 `tools/azure_devops.py`（REST API 7.1 + git，含分支保護、repo 白名單、draft PR）。 |
| 每個 agent 在本機 clone 後開發/測試 | ⚠️ 需注意隔離 | Agno 的 `CodingTools` / `ShellTools` **不是沙箱**。本範本：每個 session 一個獨立 workspace、限制在 base_dir、指令白名單、非 root container；正式環境建議再加上資源限制或改用 sandbox（見 [08 安全](08-security.md)）。 |
| LLM Wiki：一個輸入、一個輸出 wiki、一個查詢 | ✅ 方向正確，調整為 Agent + Workflow + Agent | 「輸出 wiki」是多步驟且需可重現的流程（找出新 raw → 編譯頁面 → lint → 提交 PR），用 **Workflow** 比單一 agent 穩定：git/PR 用確定性的函式步驟，寫作與 lint 用 agent 步驟。 |
| 查詢 Agent | ✅ + 加強 | Karpathy 模式用 `index.md` 導覽；頁面多時加上 **pgvector hybrid search** 補強召回，兩者並用。 |
| Wiki 的寫入 | ➕ 建議 | 所有寫入（含 ingest）都走 **draft PR**，人類審核後合併；合併後由 pipeline 呼叫 `/admin/wiki/reindex` 更新索引。 |
| 打包進 AgentOS repo | ✅ | 本 repo 即為 AgentOS repo（結構參考 `agno-agi/agent-infra-docker`），Docker image 內含所有 agent；home repo 內容在執行期 clone。 |
| 模型設定（你的回覆：「自建 repo」） | 📝 假設 | 我們解讀為「模型設定放在自建的 home repo」：`config/models.yaml` 定義 profile，可切換 OpenAI 相容端點（含自建 vLLM / Ollama / LiteLLM）、Azure OpenAI、Anthropic；**金鑰只放環境變數**。若意思不同，只需改 `core/models.py`。 |

## 3. 什麼改動需要重新部署？

| 改動 | 生效方式 |
|---|---|
| home repo `AGENTS.md`、`agents/<name>/AGENTS.md` | 合併 + reload/pull 後，下一次執行生效 |
| home repo `skills/**`、agent 的 skills 清單 | `POST /admin/home-repo/reload` |
| home repo `config/repos.yaml` | 下一次工具呼叫生效 |
| home repo `config/models.yaml`、agent 的 `model` / `repos` | 重新啟動 AgentOS |
| 本 repo（新增 agent、tools、workflow） | 重新 build image 並部署 |

## 4. 執行期資料流（以 Coding Agent 為例）

```mermaid
sequenceDiagram
  participant U as 使用者 / UI
  participant OS as AgentOS
  participant H as home repo (本機 clone)
  participant W as session workspace
  participant ADO as Azure DevOps
  U->>OS: POST /agents/coding-agent/runs (session_id)
  OS->>H: 讀 AGENTS.md + skills 清單
  OS->>W: 建立 .workspaces/coding/<session>
  OS->>ADO: clone_repository("backend")
  OS->>W: 讀/改檔、run_shell pytest
  OS->>ADO: commit_and_push(agent/xxx) + create_pull_request (draft)
  OS-->>U: PR 連結 + 摘要
```
