"""Test agent.

Clones a code repo (or checks out a PR's source branch), runs the test suite defined
in ``config/repos.yaml`` / the repo itself, analyses failures and posts a test report
as a PR comment.
"""

from pathlib import Path
from typing import Any

from agno.agent import Agent

from core.agent_factory import build_agent, coding_tools
from tools.azure_devops import AzureDevOpsTools

AGENT_NAME = "tester"


def build_tools(workspace: Path, cfg: dict[str, Any]) -> list:
    return [
        AzureDevOpsTools(workspace, allowed_repos=cfg.get("repos")),
        coding_tools(workspace, write=True, shell=True),
    ]


def get_agent(workspace_owner: str | None = None) -> Agent:
    return build_agent(
        AGENT_NAME,
        agent_id="test-agent" if workspace_owner is None else f"test-agent-{workspace_owner}",
        display_name="Test Agent",
        description="Runs and analyses tests for an Azure DevOps repo or PR and reports back on the PR.",
        tools_builder=build_tools,
        workspace_owner=workspace_owner,
    )
