# 02 Home Repo

Home repo 是 **Agent 行為的唯一來源**：AgentOS 的程式碼只負責「怎麼跑」，home repo 決定「做什麼、怎麼做」。
範例在 [`examples/home-repo/`](../examples/home-repo)。

## 1. 建立

1. 在 Azure DevOps 建立 repo，例如 `AI-Platform/agent-home`。
2. 複製 `examples/home-repo/` 的內容進去，依公司情況修改 `config/*.yaml`。
3. 設定 branch policy：`main` 需要 PR + 至少 1 位 reviewer + build validation（執行 `scripts/validate_home_repo.py`，見 [07](07-packaging-deploy.md)）。
4. AgentOS 環境變數：
   ```
   HOME_REPO_URL=https://dev.azure.com/contoso/AI-Platform/_git/agent-home
   HOME_REPO_BRANCH=main
   ADO_PAT=<讀 home repo、讀寫 code/wiki repo 的 PAT>
   ```
   本機開發可不設 `HOME_REPO_URL`，改用 `HOME_REPO_LOCAL_PATH=examples/home-repo`（或你本機 clone 的路徑）。

## 2. 結構

```
AGENTS.md                      全域規則（所有 agent 的 instructions 開頭）
agents/<agent-name>/AGENTS.md  個別 agent 的角色與流程
skills/<skill-name>/
  SKILL.md                     必要。YAML frontmatter + 指令
  references/*.md              選用。agent 用 get_skill_reference 讀取
  scripts/*                    選用。agent 用 get_skill_script 讀取/執行
config/agents.yaml             agent → model、skills、repos、tool_call_limit
config/models.yaml             模型 profile 與 embedder
config/repos.yaml              Azure DevOps repo 清單（alias → project/repository/branch/指令）
config/mcp.yaml                （選用）MCP server 清單
```

### `config/agents.yaml`

```yaml
agents:
  coding:                       # = agents/coding/AGENTS.md = Python 裡的 AGENT_NAME
    display_name: Coding Agent
    description: ...
    model: coder                # config/models.yaml 的 profile
    skills: [code-change, test-runner, ado-pull-request]
    repos: [backend]            # 只能 clone / push 這些 repo（白名單）
    tool_call_limit: 200
```

### `config/models.yaml`

```yaml
default: default
models:
  default: {provider: openai_like, id: gpt-4.1, base_url_env: LLM_BASE_URL, api_key_env: LLM_API_KEY}
  azure:   {provider: azure_openai, id: gpt-4.1, deployment: gpt-4.1, endpoint_env: AZURE_OPENAI_ENDPOINT, api_key_env: AZURE_OPENAI_API_KEY}
  claude:  {provider: anthropic, id: claude-sonnet-4-5, api_key_env: ANTHROPIC_API_KEY}
embedder: {id: text-embedding-3-small, dimensions: 1536, base_url_env: EMBEDDER_BASE_URL, api_key_env: EMBEDDER_API_KEY}
```

- `provider`：`openai_like`（任何 OpenAI 相容端點，含自建 vLLM / Ollama / LiteLLM）、`openai`、`azure_openai`、`anthropic`。
- 任何欄位都可用 `<欄位>_env` 指向環境變數。**禁止**在 home repo 放金鑰（驗證腳本會擋 `api_key`）。
- `params:` 會原樣傳給 Agno model（例如 `temperature`、`max_tokens`）。
- 想新增 provider（例如 Gemini、Bedrock）：修改 `core/models.py` 的 `build_model`。

### `config/repos.yaml`

```yaml
organization_url: https://dev.azure.com/contoso   # 可被 ADO_ORG_URL 覆寫
repos:
  backend:
    kind: code
    project: Platform
    repository: backend-service
    default_branch: main
    setup_command: "pip install -e .[dev]"
    lint_command: "ruff check ."
    test_command: "pytest -q"
```

## 3. Skill 格式（Agno 驗證規則）

```markdown
---
name: code-change            # 必須 = 資料夾名稱；小寫英數與 '-'，≤ 64 字
description: 做什麼 + 何時使用（≤ 1024 字）。agent 靠這段決定要不要載入。
license: (選用)
allowed-tools: (選用)
compatibility: (選用)
metadata:                    # (選用) 任意 key/value
  owner: ai-platform
---
# 內文：步驟、規則、範例
```

只允許上述 frontmatter 欄位，否則 Agno 會拒絕載入。新增 skill 可用 `templates/skill/SKILL.md.tmpl`，
`scripts/new_agent.py --skills a,b` 也會自動建立缺少的 skill 骨架。

**撰寫建議**
- `description` 寫清楚「什麼時候用」，agent 只會先看到 name + description（漸進揭露）。
- SKILL.md 保持精簡（< 300 行），長內容放 `references/`。
- 用英文寫 skill 主體對多數模型效果較穩定；面向使用者的輸出格式可要求繁中。
- skill 是**流程知識**；「agent 是誰、能碰什麼」寫在 `agents/<name>/AGENTS.md`。

## 4. 熱更新

```powershell
curl -X POST http://localhost:8000/admin/home-repo/reload -H "X-Admin-Token: $env:ADMIN_TOKEN"
curl http://localhost:8000/admin/home-repo -H "X-Admin-Token: $env:ADMIN_TOKEN"   # 查看目前 revision
```

建議在 home repo 的 Azure Pipeline 中，`main` 合併後自動呼叫 reload。多副本部署時，每個副本都要呼叫（或以重新部署代替）。

## 5. 驗證

```powershell
uv run python scripts/validate_home_repo.py --home-repo ..\agent-home
```

會檢查：YAML 語法、model profile、skills frontmatter、`agents.yaml` 參照的 AGENTS.md / skills / repos 是否存在、是否誤放金鑰。
