# 06 Test Agent

檔案：`agents/tester.py`、home repo `agents/tester/AGENTS.md`、skills `test-runner` / `ado-pull-request`。
工具與 Coding Agent 相同（`AzureDevOpsTools` + `CodingTools` 含 `run_shell`），但指令要求**不修改產品程式碼**。

## 1. 使用情境

| 情境 | 輸入範例 |
|---|---|
| 驗證 PR | `repo: backend，測試 PR 123` → `checkout_pull_request` → 跑 setup/lint/test → 在 PR 留下測試報告 |
| 整個 repo 健檢 | `repo: backend，跑完整測試並分析失敗原因` |
| 補測試 | `repo: backend，為 billing 模組補單元測試` → 在 `agent/` 分支加測試、開 draft PR |
| Coding → Test | 使用 `code-and-test` workflow（下節） |

## 2. `code-and-test` Workflow

`workflows/code_and_test.py`：
1. `implement`：Coding Agent 實作並開 draft PR。
2. `test`：Test Agent 在**同一個 workspace** 重新跑完整測試、分類失敗原因，並以 `comment_on_pull_request` 回寫報告。

```powershell
curl -X POST http://localhost:8000/workflows/code-and-test/runs `
  -F "message=repo: backend`ntask: Add GET /healthz returning build version" -F "stream=false"
```

## 3. 測試報告格式

定義在 `skills/test-runner/SKILL.md`：結果統計、失敗表（測試 / 類別：產品錯誤、測試錯誤、環境 / 根因 / 建議修正）、備註。
要改成公司格式，只需修改 skill 並 reload。

## 4. 從 Azure Pipeline 觸發（選用）

PR 建立時由 pipeline 呼叫：
```yaml
- script: |
    curl -sf -X POST "$(AGENTOS_URL)/agents/test-agent/runs" \
      -H "Authorization: Bearer $(OS_SECURITY_KEY)" \
      -F "message=repo: backend，測試 PR $(System.PullRequest.PullRequestId) 並在 PR 留言" \
      -F "stream=false"
  displayName: Ask Test Agent
```
（AgentOS 認證方式見 [08 安全](08-security.md)。）
