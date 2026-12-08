"""Admin endpoints mounted on the AgentOS FastAPI app (protected by X-Admin-Token)."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from starlette.concurrency import run_in_threadpool

from core.home_repo import get_home_repo
from core.settings import get_settings
from core.workspace import cleanup_workspaces


def require_admin(x_admin_token: str = Header(default="")) -> None:
    expected = get_settings().admin_token
    if not expected or not hmac.compare_digest(x_admin_token, expected):
        raise HTTPException(status_code=401, detail="Invalid admin token")


router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/home-repo")
def home_repo_status() -> dict:
    hr = get_home_repo()
    return {
        "source": hr.settings.home_repo_url or str(hr.path),
        "branch": hr.settings.home_repo_branch,
        "revision": hr.revision,
        "skills": sorted(p.name for p in hr.skills_dir.iterdir() if p.is_dir()) if hr.skills_dir.exists() else [],
    }


@router.post("/home-repo/reload")
async def reload_home_repo() -> dict:
    """Pull the home repo and reload skills. AGENTS.md changes apply on the next run automatically.

    Changes to config/models.yaml or tool wiring in config/agents.yaml require a restart.
    """
    return await run_in_threadpool(get_home_repo().reload)


@router.post("/wiki/reindex")
async def wiki_reindex() -> dict:
    """Pull the wiki default branch into the mirror and upsert pages into pgvector."""
    from core.wiki import reindex_wiki

    return await run_in_threadpool(reindex_wiki)


@router.post("/workspaces/cleanup")
def workspaces_cleanup(max_age_hours: float = 24) -> dict:
    return {"removed": cleanup_workspaces(max_age_hours)}
