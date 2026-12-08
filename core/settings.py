"""Runtime settings read from environment variables.

Everything that is *secret* or *environment specific* lives in env vars.
Everything that is *behaviour* (models, repos, which skills an agent uses) lives in the home repo.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (PROJECT_ROOT / p)


@dataclass(frozen=True)
class Settings:
    home_repo_url: str
    home_repo_branch: str
    home_repo_dir: Path
    home_repo_local_path: Path
    workspace_root: Path
    wiki_mirror_dir: Path
    ado_org_url: str
    ado_pat: str
    admin_token: str
    runtime_env: str

    @property
    def home_repo_is_remote(self) -> bool:
        return bool(self.home_repo_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        home_repo_url=os.getenv("HOME_REPO_URL", "").strip(),
        home_repo_branch=os.getenv("HOME_REPO_BRANCH", "main").strip() or "main",
        home_repo_dir=_path(os.getenv("HOME_REPO_DIR", ".home-repo")),
        home_repo_local_path=_path(os.getenv("HOME_REPO_LOCAL_PATH", "examples/home-repo")),
        workspace_root=_path(os.getenv("WORKSPACE_ROOT", ".workspaces")),
        wiki_mirror_dir=_path(os.getenv("WIKI_MIRROR_DIR", ".wiki-mirror")),
        ado_org_url=os.getenv("ADO_ORG_URL", "").strip().rstrip("/"),
        ado_pat=os.getenv("ADO_PAT", "").strip(),
        admin_token=os.getenv("ADMIN_TOKEN", "").strip(),
        runtime_env=os.getenv("RUNTIME_ENV", "dev"),
    )
