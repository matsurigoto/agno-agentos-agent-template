# 03 新增 Agent — 步驟清單

> 給同仁與 AI 助理（Claude Code / Copilot）。照順序做，每一步都有可驗證的結果。

## 0. 先決定 agent 類型

| 問題 | 是 → | 否 → |
|---|---|---|
| 需要讀寫 Azure DevOps repo 的檔案？ | `--kind repo` | `--kind basic` |
| 需要修改檔案 / push / 開 PR？ | 預設（可寫） | 加 `--read-only` |
| 需要執行指令（測試、build）？ | 加 `--shell` | 不加 |
| 是多個固定步驟、需要可重現？ | 做成 **Workflow**（見第 7 步） | 單一 agent |
| 需要搜尋向量知識庫？ | 參考 `agents/wiki_query.py` 傳 `knowledge=` | — |

命名：agent 名稱用 **kebab-case**（`release-notes`），Python 模組自動轉為 `release_notes.py`。

## 1. 產生骨架

```powershell
uv run python scripts/new_agent.py release-notes `
  --kind repo --repos backend --skills release-notes,ado-pull-request `
  --description "Generates release notes from merged PRs and opens a PR" `
  --home-repo examples/home-repo      # 正式開發時指向你本機 clone 的 home repo
```

產生 / 修改：

| 檔案 | 位置 |
|---|---|
| `agents/release_notes.py` | 本 repo |
| `agents/__init__.py`（註冊） | 本 repo |
| `agents/release-notes/AGENTS.md` | home repo |
| `config/agents.yaml`（新增一段） | home repo |
| `skills/release-notes/SKILL.md`（不存在才建立） | home repo |

## 2. 撰寫 `agents/<name>/AGENTS.md`（home repo）

包含：**角色**、**流程**（編號步驟，指明何時讀哪個 skill、呼叫哪個工具）、**限制**、**輸出格式**。
參考 `examples/home-repo/agents/coding/AGENTS.md`。全域規則已在 home repo 根目錄 `AGENTS.md`，不要重複。

## 3. 撰寫 skill（home repo）

把 `SKILL.md` 的 TODO 填完。優先重用既有 skill（`code-change`、`test-runner`、`ado-pull-request`…）。

## 4. 調整 `config/agents.yaml`

確認 `model`、`skills`、`repos`、`tool_call_limit`。repo alias 必須存在於 `config/repos.yaml`。

## 5. （選用）客製 Python

`agents/<module>.py` 只在需要時修改，例如：

```python
from agno.tools.mcp import MCPTools


def get_agent() -> Agent:
    return build_agent(
        AGENT_NAME,
        agent_id="release-notes",
        static_tools=[MCPTools(transport="streamable-http", url=os.environ["DOCS_MCP_URL"])],
        output_schema=ReleaseNotes,  # 任何 agno.agent.Agent 參數都可傳入
    )
```

規則：
- **一律用 `core.agent_factory.build_agent`**，不要直接 `Agent(...)`，才能吃到 home repo 的模型/指令/skills。
- 需要 workspace 的工具放進 `build_tools(workspace, cfg)`；不要自行 `git clone` 到其他路徑。
- 新工具寫成 `agno.tools.Toolkit` 子類別放 `tools/`，每個工具方法要有 docstring（Args/Returns），錯誤回傳 `"Error: ..."` 字串，並附單元測試。
- 機密一律從環境變數讀，並加入 `.env.example`。

## 6. 驗證

```powershell
uv run python scripts/validate_home_repo.py --home-repo <home repo 路徑>
uv run pytest
uv run ruff check . ; uv run ruff format --check .
```

`tests/test_app.py` 會載入整個 AgentOS 並檢查所有 agent 能建立。新增 agent 後請在
`test_agentos_registers_agents_and_workflows` 的預期集合加入新 id；若有自建工具，新增對應測試。

本機實測：

```powershell
docker compose up -d pgvector
uv run uvicorn app.main:app --reload
# 另開視窗
curl -X POST http://localhost:8000/agents/release-notes/runs -F "message=產生 backend 最近的 release notes" -F "stream=false" -F "session_id=dev-1"
```

或在 [os.agno.com](https://os.agno.com) 連接 `http://localhost:8000` 用聊天介面測試。

## 7. 做成 Workflow（多步驟）

參考 `workflows/wiki_compile.py`：
- **確定性**的事（clone、計算清單、commit、PR）用 Python 函式步驟：`Step(name=..., executor=fn)`，
  函式簽章 `fn(step_input: StepInput, run_context: RunContext) -> StepOutput`，`StepOutput(stop=True)` 可提前結束。
- **需要判斷/寫作**的事用 agent 步驟：`Step(name=..., agent=build_agent(..., workspace_owner=WORKFLOW_ID))`。
- 同一 workflow 的步驟以 `workspace_owner=WORKFLOW_ID` 共享 workspace。
- 在 `workflows/__init__.py` 註冊（`# <new-workflow-*>` 標記處）。
- 進階：`Loop`、`Parallel`、`Router`、`Condition` 皆可從 `agno.workflow` 匯入。

## 8. 提交

1. home repo：PR（AGENTS.md、skills、config）→ 合併。
2. 本 repo：PR（agents/*.py、registry、tests）→ CI 通過 → 合併 → 建置 image → 部署。
3. 部署後呼叫 `/admin/home-repo/reload`（若 home repo 比 image 晚合併）。

## Checklist（PR 描述可直接貼）

- [ ] agent 名稱 kebab-case，`AGENT_NAME` = `config/agents.yaml` key = home repo 資料夾名
- [ ] 使用 `build_agent`；工具需要 workspace 時用 `tools_builder`
- [ ] `AGENTS.md` 有角色 / 流程 / 限制 / 輸出格式
- [ ] skills 通過 `validate_home_repo.py`
- [ ] repo 白名單最小化；不需要寫入就 `--read-only`；不需要指令就不開 shell
- [ ] 新增的環境變數寫進 `.env.example`
- [ ] `pytest`、`ruff` 通過
