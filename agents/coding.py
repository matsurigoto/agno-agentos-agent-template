"""Coding agent.

Clones a code repo from Azure DevOps into its session workspace, implements a change
following the home-repo skills, runs the repo's checks, pushes an ``agent/*`` branch
and opens a draft PR.
"""

from pathlib import Path
from typing import Any

from agno.agent import Agent

from core.agent_factory import build_agent, coding_tools
from tools.azure_devops import AzureDevOpsTools

AGENT_NAME = "coding"


def build_tools(workspace: Path, cfg: dict[str, Any]) -> list:
    return [
        AzureDevOpsTools(workspace, allowed_repos=cfg.get("repos")),
        coding_tools(workspace, write=True, shell=True),
    ]


def get_agent(workspace_owner: str | None = None) -> Agent:
    return build_agent(
        AGENT_NAME,
        agent_id="coding-agent" if workspace_owner is None else f"coding-agent-{workspace_owner}",
        display_name="Coding Agent",
        description="Implements changes in an Azure DevOps code repo and opens a draft PR.",
        tools_builder=build_tools,
        workspace_owner=workspace_owner,
    )
