# AGENTS.md — rules for AI coding assistants (Claude Code, Copilot, Codex …)

This repo is the company **Agno AgentOS** service. Agents are Python factories registered in AgentOS;
their behaviour (instructions, skills, model, allowed repos) comes from the **home repo**
(`examples/home-repo/` locally, an Azure DevOps repo in production). Human docs are in `docs/` (Traditional Chinese).

## Commands
```
uv sync                                   # install
uv run pytest                             # tests (no DB / LLM / Azure DevOps needed)
uv run ruff check . ; uv run ruff format .
uv run python scripts/new_agent.py <kebab-name> [--kind basic|repo] [--repos a,b] [--skills x,y] [--shell] [--read-only] [--home-repo PATH]
uv run python scripts/validate_home_repo.py [--home-repo PATH]
uv run uvicorn app.main:app --reload      # needs Postgres: docker compose up -d pgvector
```

## Creating a new agent — follow exactly
1. Run `scripts/new_agent.py` (never hand-create the registry entries). Name is kebab-case.
2. Fill in `<home-repo>/agents/<name>/AGENTS.md` (role, numbered workflow, limits, output format; zh-TW).
3. Fill in / reuse skills under `<home-repo>/skills/`. SKILL.md frontmatter allows only
   `name, description, license, allowed-tools, metadata, compatibility`; `name` == folder name.
4. Adjust `<home-repo>/config/agents.yaml` (model, skills, repos, tool_call_limit).
5. Only edit `agents/<module>.py` if extra tools/params are needed. Always go through
   `core.agent_factory.build_agent`; never instantiate `agno.agent.Agent` directly.
6. Add the new agent id to `tests/test_app.py::test_agentos_registers_agents_and_workflows`.
7. Run `validate_home_repo.py`, `pytest`, `ruff`. Full checklist: `docs/03-create-agent.md`.

## Conventions
- Agent name (kebab-case) == `AGENT_NAME` == key in `config/agents.yaml` == folder in home repo `agents/`.
- Repo-bound tools must be created in a `build_tools(workspace, cfg)` builder (one workspace per session).
- Azure DevOps access only through `tools/azure_devops.AzureDevOpsTools` (repo allow-list, `agent/*` branches, draft PRs).
  Never put PATs in URLs, git config, logs or files.
- Multi-step deterministic processes → `workflows/` with function steps for git/PR and agent steps for reasoning.
- New toolkits: subclass `agno.tools.Toolkit`, docstrings with Args/Returns on every tool, return `"Error: ..."` strings
  instead of raising, unit-test with `httpx.MockTransport` / local bare git repos (see `tests/test_azure_devops.py`).
- Secrets only via env vars; document new ones in `.env.example`. Never commit `.env`.
- Code comments in English; user-facing docs in Traditional Chinese.
- Target Agno 3.3.x. Verify Agno APIs against the installed source in `.venv/Lib/site-packages/agno` before using them.
