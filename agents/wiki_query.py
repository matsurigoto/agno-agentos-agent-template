"""LLM Wiki - Query agent.

Answers questions from the compiled wiki: navigates ``wiki/index.md`` in a read-only
mirror of the wiki repo and uses pgvector hybrid search, always citing page paths.
"""

from agno.agent import Agent

from core.agent_factory import build_agent, coding_tools
from core.settings import get_settings
from core.wiki import get_wiki_knowledge

AGENT_NAME = "wiki-query"


def get_agent() -> Agent:
    mirror = get_settings().wiki_mirror_dir
    return build_agent(
        AGENT_NAME,
        agent_id="wiki-query",
        display_name="Wiki Query",
        description="Answers questions from the company LLM wiki with citations.",
        static_tools=[coding_tools(mirror, write=False, shell=False)],
        knowledge=get_wiki_knowledge(),
        search_knowledge=True,
    )
