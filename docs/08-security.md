# 08 安全

Coding / Test agent 會在 container 內**執行 LLM 決定的指令**，請把 AgentOS 視為「可執行任意程式碼的服務」來保護。

## 1. 已內建的防護

| 風險 | 防護 | 位置 |
|---|---|---|
| Agent 讀寫 workspace 以外的檔案 | `CodingTools(restrict_to_base_dir=True)`；每 session 獨立 workspace | `core/agent_factory.py`、`core/workspace.py` |
| 執行任意指令 | `run_shell` 不經 shell（無 `&&`、`|`、`cd`），只允許白名單指令 | `EXTRA_ALLOWED_COMMANDS` |
| 動到不該動的 repo | `config/agents.yaml` 的 `repos` 白名單 | `tools/azure_devops.py` |
| 直接改預設分支 | 只能 push `agent/*`，拒絕預設分支；PR 預設 draft | `tools/azure_devops.py` |
| PAT 外洩 | PAT 每次以 `http.extraHeader` 傳給 git，不寫入 `.git/config`；錯誤訊息遮蔽 PAT | `core/git.py` |
| 金鑰進 home repo | 模型設定只放 `*_env`；驗證腳本擋 `api_key` | `scripts/validate_home_repo.py` |
| 管理 API 被濫用 | `/admin/*` 需 `X-Admin-Token`（未設定時一律拒絕） | `app/admin.py` |
| Container 權限 | 非 root 使用者 | `Dockerfile` |

## 2. ⚠️ 仍需注意（非沙箱）

Agno 的 `CodingTools` / `ShellTools` **不是沙箱**：
- 白名單中的 `python`、`pytest`、`npm` 等本身就能執行任意程式碼（例如 repo 的測試或惡意 `setup.py`），也就能讀取 container 的環境變數（含 `ADO_PAT`、LLM key）。
- 不同 session 在同一個 container 中執行，理論上可互相讀取 workspace。

**正式環境建議**（依風險擇一或併用）：
1. 只讓 agent 處理**受信任的內部 repo**；不要對外部貢獻者的 PR 自動執行 Test Agent。
2. Coding / Test agent 獨立部署（另一個 AgentOS container），只給它需要的機密；Wiki / 查詢類 agent 另行部署。
3. 限制 container 對外網路（只允許 Azure DevOps、LLM endpoint、套件來源）。
4. 進一步：把 `run_shell` 改成呼叫一次性的 sandbox（如 Azure Container Apps dynamic sessions、Docker-in-Docker、E2B/Daytona 等 Agno 工具），本範本的 `ToolsBuilder` 結構可直接替換。
5. 設定 `tool_call_limit`（`config/agents.yaml`）避免失控迴圈與成本暴衝。

## 3. Azure DevOps PAT

- 建立專用的**服務帳號**（agent 的 commit / PR 都以它的身分出現）。
- PAT scope：**Code (Read & Write)**（clone、push、PR、PR 留言）。不要給 Full access。
- 服務帳號只加入需要的 project / repo 權限；在 repo 設定 branch policy（預設分支需 PR + reviewer），即使 PAT 外洩也無法直接改 `main`。
- 定期輪替，存在 Key Vault。
- 進階：改用 Entra ID service principal / managed identity 取得 Azure DevOps token（替換 `core/git.py` 與 `AzureDevOpsClient` 的認證即可）。

## 4. AgentOS API 認證

| 方式 | 設定 |
|---|---|
| 共用金鑰（簡單） | 環境變數 `OS_SECURITY_KEY`；呼叫端帶 `Authorization: Bearer <key>` |
| JWT / SSO（建議） | `JWT_VERIFICATION_KEY` 或 `JWT_JWKS_FILE`（例如 Entra ID 的 JWKS），並在 `AgentOS(authorization=True)` 啟用 RBAC |

`/admin/*` 為本範本自建路由，另以 `ADMIN_TOKEN` 保護。

## 5. 資料

- Session、memory、wiki 向量都存在你自己的 Postgres（AgentOS 不會把資料送到 Agno 雲端；`AGNO_TELEMETRY=false` 關閉遙測）。
- Wiki 的 `confidentiality: restricted` 內容不收錄（`wiki-ingest` skill 規則）；若有不同機密等級的知識，請分成不同 wiki repo 與不同 query agent。
