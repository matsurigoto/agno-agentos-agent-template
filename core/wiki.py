"""LLM Wiki helpers (Karpathy-style wiki stored as Markdown in an Azure DevOps repo).

Wiki repo layout:

    AGENTS.md          wiki schema / conventions (the "schema" layer)
    raw/               immutable source documents added by the ingest agent
    wiki/index.md      catalog of every page (one line per page)
    wiki/log.md        append-only chronological log
    wiki/<type>/*.md   LLM-owned pages: sources/, entities/, concepts/, ...
    wiki/.compiled.json manifest of raw files already compiled

The query agent reads a read-only mirror of the default branch plus a pgvector
index of ``wiki/**/*.md`` (hybrid search) that is rebuilt by ``reindex_wiki``.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from agno.knowledge.knowledge import Knowledge
from agno.vectordb.pgvector import PgVector, SearchType

from core.git import clone_or_update
from core.home_repo import HomeRepo, get_home_repo
from core.models import get_embedder
from core.settings import get_settings
from db.session import get_postgres_db
from db.url import db_url

MANIFEST = "wiki/.compiled.json"


def wiki_repo_alias() -> str:
    return os.getenv("WIKI_REPO_ALIAS", "wiki")


@lru_cache(maxsize=1)
def get_wiki_knowledge() -> Knowledge:
    return Knowledge(
        name="Company Wiki",
        description="Compiled LLM wiki pages (Markdown) from the wiki repo",
        vector_db=PgVector(
            table_name="wiki_pages",
            db_url=db_url,
            search_type=SearchType.hybrid,
            embedder=get_embedder(),
        ),
        contents_db=get_postgres_db(),
    )


def wiki_clone_url(home_repo: HomeRepo | None = None) -> tuple[str, str]:
    from tools.azure_devops import AzureDevOpsClient

    hr = home_repo or get_home_repo()
    repo = hr.repo(wiki_repo_alias())
    url = repo.get("url") or AzureDevOpsClient(hr.organization_url(), hr.settings.ado_pat).clone_url(
        repo["project"], repo["repository"]
    )
    return url, repo.get("default_branch", "main")


def sync_wiki_mirror(home_repo: HomeRepo | None = None) -> str:
    hr = home_repo or get_home_repo()
    url, branch = wiki_clone_url(hr)
    return clone_or_update(url, get_settings().wiki_mirror_dir, branch, pat=hr.settings.ado_pat or None)


def reindex_wiki(home_repo: HomeRepo | None = None, knowledge: Knowledge | None = None) -> dict:
    """Pull the wiki default branch and upsert every ``wiki/**/*.md`` page into pgvector."""
    revision = sync_wiki_mirror(home_repo)
    kb = knowledge or get_wiki_knowledge()
    root = get_settings().wiki_mirror_dir
    pages = sorted((root / "wiki").rglob("*.md")) if (root / "wiki").exists() else []
    for page in pages:
        rel = page.relative_to(root).as_posix()
        kb.insert(
            name=rel,
            path=str(page),
            metadata={"path": rel, "section": page.parent.name},
            upsert=True,
        )
    return {"revision": revision, "pages_indexed": len(pages)}


def load_manifest(repo_root: Path) -> dict[str, str]:
    f = repo_root / MANIFEST
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def pending_raw_files(repo_root: Path) -> list[str]:
    """Raw source files not yet recorded in the compile manifest."""
    raw = repo_root / "raw"
    if not raw.exists():
        return []
    done = load_manifest(repo_root)
    return [
        p.relative_to(repo_root).as_posix()
        for p in sorted(raw.rglob("*"))
        if p.is_file() and not p.name.startswith(".") and p.relative_to(repo_root).as_posix() not in done
    ]


def mark_compiled(repo_root: Path, files: list[str], marker: str) -> None:
    manifest = load_manifest(repo_root)
    manifest.update(dict.fromkeys(files, marker))
    f = repo_root / MANIFEST
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
