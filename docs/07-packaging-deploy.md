# 07 打包與部署

## 1. Image 內容

`Dockerfile`（基底 `agnohq/python:3.12`）：
- 安裝 `git`（clone home / wiki / code repo 用）。
- 以 `uv pip install -r pyproject.toml` 安裝依賴。
- 非 root 使用者 `app`（uid 61000）。
- 可寫目錄都在 `/data`：`/data/home-repo`、`/data/workspaces`、`/data/wiki-mirror`（建議掛 volume）。
- `scripts/entrypoint.sh`：`WAIT_FOR_DB=true` 時等待資料庫，`chill` 指令啟動 `uvicorn app.main:app --host 0.0.0.0 --port 8000`。

**所有 agent 都打包在同一個 image**。新增 agent → 合併到本 repo → CI build 新 image → 部署。
Coding / Test agent 要執行的語言工具鏈（Node、.NET、Java…）也要裝進 image（或依語言拆成多個 AgentOS 部署）。

## 2. 本機

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose logs -f agentos
```

`compose.yaml` 預設使用 image 內的 `examples/home-repo`；要接真正的 home repo，在 `.env` 設定 `HOME_REPO_URL` 與 `ADO_PAT`。

## 3. 正式環境（Azure 建議）

| 元件 | 建議 |
|---|---|
| AgentOS | Azure Container Apps 或 AKS；1 個以上副本 |
| 資料庫 | Azure Database for PostgreSQL Flexible Server，啟用 `vector` extension |
| 機密 | Azure Key Vault → 環境變數（`ADO_PAT`、`LLM_API_KEY`、`OS_SECURITY_KEY`、`ADMIN_TOKEN`…） |
| 儲存 | `/data` 掛 Azure Files（或接受 ephemeral：home repo 啟動時會重新 clone） |
| Registry | Azure Container Registry |

注意事項：
- **多副本**：workspace 在本機磁碟，同一 session 必須打到同一副本（啟用 session affinity），或只跑 1 個副本處理 coding/test。
- `/admin/home-repo/reload` 只影響收到請求的副本；多副本時以「滾動重啟」代替。
- 設定 `RUNTIME_ENV=prd`，並設定 `OS_SECURITY_KEY` 或 JWT（見 [08](08-security.md)）。

## 4. Azure Pipelines

### 本 repo（AgentOS）
```yaml
trigger: [main]
pool: { vmImage: ubuntu-latest }
steps:
  - script: pip install uv && uv sync
    displayName: Install
  - script: uv run ruff check . && uv run ruff format --check . && uv run pytest -q
    displayName: Lint & test
  - task: Docker@2
    inputs:
      containerRegistry: acr-connection
      repository: company-agentos
      command: buildAndPush
      tags: $(Build.BuildId)
  # 之後：az containerapp update --image ...
```

### Home repo
```yaml
trigger: [main]
pr: [main]
steps:
  - checkout: self
  - checkout: git://AI-Platform/agentos       # 本 repo，取得驗證腳本
  - script: |
      pip install uv
      cd agentos && uv sync
      uv run python scripts/validate_home_repo.py --home-repo ../agent-home
    displayName: Validate home repo
  - script: |
      curl -sf -X POST "$(AGENTOS_URL)/admin/home-repo/reload" -H "X-Admin-Token: $(ADMIN_TOKEN)"
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
    displayName: Reload AgentOS
```

### Wiki repo
`main` 合併後呼叫 `POST /admin/wiki/reindex`；另設排程 pipeline 呼叫 `POST /workflows/wiki-compile/runs`。

## 5. 升級 Agno

1. 改 `pyproject.toml` 版本範圍 → `uv lock --upgrade-package agno`。
2. `uv run pytest`（`tests/test_app.py` 會載入整個 AgentOS，可抓到大多數 API 變動）。
3. 對照 [Agno changelog](https://github.com/agno-agi/agno/releases) 檢查 `Skills`、`CodingTools`、`Workflow` 的變更。
