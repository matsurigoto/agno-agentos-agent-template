# Home Repo（範例）

這是公司 **Agent Home Repo** 的範例結構。正式環境請把這個資料夾的內容放到 Azure DevOps 上獨立的 repo
（例如 `AI-Platform/agent-home`），並在 AgentOS 設定 `HOME_REPO_URL`。

AgentOS 啟動時會 clone 這個 repo；之後呼叫 `POST /admin/home-repo/reload` 就會 `git pull` 並重新載入 skills。

```
AGENTS.md                     所有 agent 共用的全域規則
agents/<agent-name>/AGENTS.md 每個 agent 的角色說明與工作流程（每次執行都重新讀取）
skills/<skill-name>/SKILL.md  Agent Skills（Anthropic Agent Skills 格式）
config/agents.yaml            agent → model / skills / 可存取 repo
config/models.yaml            模型設定檔（只放 env 變數名稱，不放金鑰）
config/repos.yaml             Azure DevOps repo 清單（wiki repo、code repo …）
```

| 變更內容 | 生效方式 |
|---|---|
| `AGENTS.md`、`agents/*/AGENTS.md` | 合併後 reload（或 pull）即可，下一次執行生效 |
| `skills/**` | `POST /admin/home-repo/reload` |
| `config/agents.yaml` 的 `skills` 清單 | `POST /admin/home-repo/reload` |
| `config/models.yaml`、`config/agents.yaml` 的 `model` / `repos` | 需重新啟動（重新部署）AgentOS |
| `config/repos.yaml` | 下一次工具呼叫即生效 |
