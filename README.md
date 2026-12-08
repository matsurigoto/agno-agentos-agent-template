# Company AgentOS — Agent 開發指南與範本

以 [Agno AgentOS](https://docs.agno.com/agent-os/introduction) 為執行平台、以 **Home Repo**（Azure DevOps 上的設定 repo）
集中管理 Agent 行為（skills、指令、模型、可存取 repo）的 Agent 開發範本。

同仁（或同仁的 Claude Code / Copilot）照著 [`docs/03-create-agent.md`](docs/03-create-agent.md) 就能在幾分鐘內新增一個 Agent，
並隨 AgentOS 一起打包成 Docker image 部署。

## 內含 Agent / Workflow

| 類型 | ID | 用途 | 產出 |
|---|---|---|---|
| Agent | `wiki-ingest` | 把知識原封不動收進 wiki repo `raw/` | Azure DevOps draft PR |
| Workflow | `wiki-compile` | raw → wiki 頁面（摘要、實體、概念、index、log）→ lint | Azure DevOps draft PR |
| Agent | `wiki-query` | 依 `index.md` + pgvector 混合檢索回答並附來源 | 回答 |
| Agent | `coding-agent` | clone code repo → 實作 → 測試 → push `agent/*` 分支 | Azure DevOps draft PR |
| Agent | `test-agent` | clone repo / checkout PR → 跑測試 → 分析 | PR 留言（測試報告） |
| Workflow | `code-and-test` | Coding Agent → Test Agent | PR + 測試報告 |

## 架構

```mermaid
flowchart LR
  subgraph ADO[Azure DevOps]
    HOME[(agent-home repo<br/>skills / AGENTS.md / config)]
    WIKI[(company-wiki repo<br/>raw/ + wiki/)]
    CODE[(code repos)]
  end
  subgraph OS[AgentOS container]
    API[FastAPI + AgentOS<br/>app/main.py]
    AG[Agents & Workflows]
    WS[/per-session workspaces/]
  end
  PG[(Postgres + pgvector<br/>sessions / memory / wiki index)]
  UI[os.agno.com Control Plane<br/>或內部 UI / API]
  HOME -- clone/pull 啟動 & /admin/home-repo/reload --> API
  AG -- clone / push agent/* / PR --> WIKI & CODE
  AG --- WS
  API --- PG
  UI --> API
```

## 快速開始（本機）

```powershell
# 1. 安裝依賴（需要 uv）
uv sync

# 2. 設定環境變數
Copy-Item .env.example .env   # 填入 LLM_BASE_URL / LLM_API_KEY / ADO_ORG_URL / ADO_PAT …

# 3. 啟動 pgvector + AgentOS
docker compose up -d --build

# 4. 開啟 http://localhost:8000/docs，或在 https://os.agno.com 新增 endpoint http://localhost:8000
```

不用 Docker 開發：`docker compose up -d pgvector` 後執行 `uv run uvicorn app.main:app --reload`。

## 文件

| 文件 | 內容 |
|---|---|
| [01 概念與架構驗證](docs/01-concepts.md) | AgentOS 核心概念、你的規劃哪些正確、哪些需要調整 |
| [02 Home Repo](docs/02-home-repo.md) | home repo 結構、skills 格式、熱更新 |
| [03 新增 Agent（步驟清單）](docs/03-create-agent.md) | **同仁 / Claude Code 必讀** |
| [04 LLM Wiki](docs/04-llm-wiki.md) | ingest / compile / query 流程 |
| [05 Coding Agent](docs/05-coding-agent.md) | 開發流程與 PR |
| [06 Test Agent](docs/06-test-agent.md) | 測試流程與報告 |
| [07 打包與部署](docs/07-packaging-deploy.md) | Docker、Azure 部署、CI |
| [08 安全](docs/08-security.md) | PAT、沙箱、權限 |

給 AI 助理的規則：[`AGENTS.md`](AGENTS.md)（Claude Code 透過 [`CLAUDE.md`](CLAUDE.md) 讀取）。

## 專案結構

```
app/            AgentOS 入口 (main.py) 與 /admin 管理 API
agents/         每個 agent 一個 .py（工廠函式 get_agent），__init__.py 為註冊表
workflows/      Workflow（wiki-compile、code-and-test）
core/           home repo 載入、模型工廠、workspace、agent 建構器、wiki 工具
tools/          自建 toolkit：AzureDevOpsTools
db/             Postgres 連線
templates/      新 agent / skill 範本（scripts/new_agent.py 使用）
scripts/        new_agent.py、validate_home_repo.py、entrypoint.sh
examples/       home-repo（範例 home repo）、wiki-repo（wiki repo 骨架）
tests/          pytest（不需要 LLM / Azure DevOps / 資料庫）
```

## 開發指令

```powershell
uv run pytest                              # 測試
uv run ruff check . ; uv run ruff format . # lint / format
uv run python scripts/new_agent.py --help  # 新增 agent
uv run python scripts/validate_home_repo.py --home-repo <path>
```

> **版本**：以 Agno 3.3.x 驗證（`agno>=3.3,<4`）。Agno 更新快速，升級前請先跑 `pytest`。
