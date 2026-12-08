"""Agent registry.

Add a new agent by creating ``agents/<module>.py`` with a ``get_agent()`` factory
(``python scripts/new_agent.py`` does this for you) and listing it below.
"""

from __future__ import annotations

from collections.abc import Callable

from agno.agent import Agent

from agents import coding, tester, wiki_ingest, wiki_query

# <new-agent-import>

AGENT_FACTORIES: list[Callable[[], Agent]] = [
    wiki_ingest.get_agent,
    wiki_query.get_agent,
    coding.get_agent,
    tester.get_agent,
    # <new-agent-factory>
]


def get_agents() -> list[Agent]:
    return [factory() for factory in AGENT_FACTORIES]
