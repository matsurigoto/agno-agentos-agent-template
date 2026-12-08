"""AgentOS entrypoint.

Run locally:   uvicorn app.main:app --reload --port 8000
In Docker:     see Dockerfile / compose.yaml
"""

from __future__ import annotations

import os
import threading

from agno.os import AgentOS
from agno.utils.log import log_warning
from fastapi import FastAPI

from agents import get_agents
from app.admin import router as admin_router
from core.home_repo import get_home_repo
from db.session import get_postgres_db
from workflows import get_workflows

# Clone/pull the home repo before building agents: agents read config/agents.yaml at build time.
get_home_repo()

base_app = FastAPI(title="Company AgentOS", version="0.1.0")
base_app.include_router(admin_router)


def _knowledge() -> list:
    from core.wiki import get_wiki_knowledge

    return [get_wiki_knowledge()]


agent_os = AgentOS(
    id="company-agentos",
    name="Company AgentOS",
    description="LLM Wiki, Coding and Test agents driven by the company home repo",
    db=get_postgres_db(),
    agents=get_agents(),
    workflows=get_workflows(),
    knowledge=_knowledge(),
    base_app=base_app,
    telemetry=os.getenv("AGNO_TELEMETRY", "false").lower() == "true",
)

app = agent_os.get_app()


def _sync_wiki_mirror() -> None:
    from core.wiki import sync_wiki_mirror

    try:
        sync_wiki_mirror()
    except Exception as e:  # best effort; /admin/wiki/reindex can be called later
        log_warning(f"Wiki mirror sync skipped: {e}")


if os.getenv("WIKI_SYNC_ON_STARTUP", "true").lower() == "true":
    threading.Thread(target=_sync_wiki_mirror, daemon=True).start()

if __name__ == "__main__":
    agent_os.serve(app="app.main:app", reload=os.getenv("RUNTIME_ENV", "dev") == "dev")
