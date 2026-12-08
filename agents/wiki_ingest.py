"""LLM Wiki - Ingest agent.

Takes knowledge from a user (pasted text, meeting notes, a document summary, a URL's
content...) and stores it as an immutable source file under ``raw/`` in the wiki repo,
then opens a draft PR. Compilation into wiki pages is done by the ``wiki-compile`` workflow.
"""

from pathlib import Path
from typing import Any

from agno.agent import Agent

from core.agent_factory import build_agent, coding_tools
from core.wiki import wiki_repo_alias
from tools.azure_devops import AzureDevOpsTools

AGENT_NAME = "wiki-ingest"


def _tools(workspace: Path, cfg: dict[str, Any]) -> list:
    return [
        AzureDevOpsTools(workspace, allowed_repos=cfg.get("repos") or [wiki_repo_alias()]),
        coding_tools(workspace, write=True, shell=False),
    ]


def get_agent() -> Agent:
    return build_agent(
        AGENT_NAME,
        agent_id="wiki-ingest",
        display_name="Wiki Ingest",
        description="Adds new knowledge as raw sources to the company wiki repo and opens a PR.",
        tools_builder=_tools,
    )
