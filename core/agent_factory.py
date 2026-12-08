"""Shared helpers that turn a home-repo agent definition into an Agno ``Agent``.

Every agent in this repo is built the same way:

* ``model``        -> profile from ``config/models.yaml`` (via ``config/agents.yaml``)
* ``instructions`` -> callable that re-reads ``AGENTS.md`` + ``agents/<name>/AGENTS.md`` each run
* ``skills``       -> skills listed for the agent in ``config/agents.yaml``
* ``tools``        -> optional *factory* called once per session, receiving the session workspace
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from agno.agent import Agent
from agno.run import RunContext
from agno.tools.coding import CodingTools

from core.home_repo import HomeRepo, get_home_repo
from core.models import get_model
from core.workspace import workspace_for
from db.session import get_postgres_db

ToolsBuilder = Callable[[Path, dict[str, Any]], list]

# Extra commands commonly needed by coding/test agents on top of Agno's default allowlist.
EXTRA_ALLOWED_COMMANDS = ["uv", "ruff", "npm", "npx", "node", "dotnet", "mvn", "gradle", "go", "make", "tox"]


def instructions_from_home_repo(agent_name: str, home_repo: HomeRepo | None = None) -> Callable[[], str]:
    def _instructions() -> str:
        return (home_repo or get_home_repo()).read_instructions(agent_name)

    _instructions.__name__ = f"instructions_{agent_name.replace('-', '_')}"
    return _instructions


def coding_tools(workspace: Path, *, write: bool = True, shell: bool = True) -> CodingTools:
    tools = CodingTools(
        base_dir=workspace,
        restrict_to_base_dir=True,
        enable_read_file=True,
        enable_edit_file=write,
        enable_write_file=write,
        enable_run_shell=shell,
        enable_grep=True,
        enable_find=True,
        enable_ls=True,
        shell_timeout=900,
    )
    if tools.allowed_commands is not None:
        tools.allowed_commands = sorted(set(tools.allowed_commands) | set(EXTRA_ALLOWED_COMMANDS))
    return tools


def session_workspace_tools(owner: str, agent_cfg: dict[str, Any], builder: ToolsBuilder) -> Callable[..., list]:
    """Wrap ``builder(workspace, agent_cfg)`` as an Agno tools factory keyed by session.

    Agno caches factory results per ``callable_tools_cache_key``; we key by session id
    so each chat session (or workflow run session) gets its own workspace.
    """

    def _tools(run_context: RunContext) -> list:
        return builder(workspace_for(owner, run_context.session_id), agent_cfg)

    return _tools


def session_cache_key(run_context: RunContext) -> str:
    return f"session:{run_context.session_id}"


def build_agent(
    agent_name: str,
    *,
    agent_id: str | None = None,
    display_name: str | None = None,
    description: str = "",
    tools_builder: ToolsBuilder | None = None,
    workspace_owner: str | None = None,
    static_tools: list | None = None,
    home_repo: HomeRepo | None = None,
    **agent_kwargs: Any,
) -> Agent:
    """Create an Agent whose behaviour is driven by the home repo.

    Args:
        agent_name: Folder name under ``agents/`` and key in ``config/agents.yaml`` (kebab-case).
        tools_builder: ``(workspace, agent_cfg) -> list`` called once per session. Use for repo-bound agents.
        workspace_owner: Workspace namespace. Defaults to ``agent_name``; workflows pass their own id so
            all steps share one workspace.
        static_tools: Tools that do not need a workspace.
    """
    hr = home_repo or get_home_repo()
    cfg = hr.agent_config(agent_name)

    tools: Any = static_tools or []
    extra: dict[str, Any] = {}
    if tools_builder is not None:
        tools = session_workspace_tools(workspace_owner or agent_name, cfg, tools_builder)
        extra["callable_tools_cache_key"] = session_cache_key

    defaults: dict[str, Any] = {
        "add_datetime_to_context": True,
        "add_history_to_context": True,
        "num_history_runs": 5,
        "markdown": True,
        "tool_call_limit": int(cfg.get("tool_call_limit", 60)),
    }
    defaults.update(agent_kwargs)

    return Agent(
        id=agent_id or agent_name,
        name=display_name or cfg.get("display_name") or agent_name,
        description=description or cfg.get("description", ""),
        model=get_model(cfg.get("model"), hr),
        db=get_postgres_db(),
        instructions=instructions_from_home_repo(agent_name, hr),
        skills=hr.skills_for(agent_name),
        tools=tools,
        **extra,
        **defaults,
    )
