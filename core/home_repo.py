"""Home repo: the single source of truth for agent behaviour.

Layout (see examples/home-repo):

    AGENTS.md                    global rules injected into every agent
    agents/<agent-name>/AGENTS.md per-agent instructions (hot reloaded every run)
    skills/<skill-name>/SKILL.md  Agent Skills (hot reloaded via /admin/home-repo/reload)
    config/agents.yaml           agent -> model, skills, allowed repos
    config/models.yaml           model profiles (OpenAI-compatible / Azure OpenAI / Anthropic)
    config/repos.yaml            Azure DevOps repos the agents may touch (wiki, code, ...)

Agno has no "git skill loader", so we clone/pull the home repo to a local dir and
point ``LocalSkills`` at it.
"""

from __future__ import annotations

import threading
import weakref
from pathlib import Path
from typing import Any

import yaml
from agno.skills import LocalSkills, Skills
from agno.skills.loaders.base import SkillLoader
from agno.skills.skill import Skill
from agno.utils.log import log_info, log_warning

from core.git import clone_or_update, redact
from core.settings import Settings, get_settings


class HomeRepoError(RuntimeError):
    pass


class HomeRepo:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._lock = threading.Lock()
        self._skills: weakref.WeakSet[Skills] = weakref.WeakSet()
        self.revision: str | None = None

    # ------------------------------------------------------------------ paths
    @property
    def path(self) -> Path:
        if self.settings.home_repo_is_remote:
            return self.settings.home_repo_dir
        return self.settings.home_repo_local_path

    @property
    def skills_dir(self) -> Path:
        return self.path / "skills"

    # ------------------------------------------------------------------- sync
    def sync(self) -> str | None:
        """Clone or pull the home repo. No-op for a local (dev) home repo."""
        with self._lock:
            if not self.settings.home_repo_is_remote:
                if not self.path.exists():
                    raise HomeRepoError(f"Local home repo not found: {self.path}")
                self.revision = "local"
                return self.revision
            try:
                self.revision = clone_or_update(
                    self.settings.home_repo_url,
                    self.path,
                    self.settings.home_repo_branch,
                    pat=self.settings.ado_pat or None,
                )
            except Exception as e:  # never leak the PAT through exceptions
                raise HomeRepoError(redact(str(e), self.settings.ado_pat)) from None
            log_info(f"Home repo synced at {self.revision}")
            return self.revision

    def ensure_ready(self) -> None:
        if self.revision is None:
            self.sync()

    # ----------------------------------------------------------------- config
    def load_yaml(self, relative: str) -> dict[str, Any]:
        f = self.path / relative
        if not f.exists():
            return {}
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise HomeRepoError(f"{relative} must be a YAML mapping")
        return data

    def agent_config(self, agent_name: str) -> dict[str, Any]:
        agents = self.load_yaml("config/agents.yaml").get("agents", {}) or {}
        return agents.get(agent_name, {}) or {}

    def repos(self) -> dict[str, dict[str, Any]]:
        return self.load_yaml("config/repos.yaml").get("repos", {}) or {}

    def repo(self, alias: str) -> dict[str, Any]:
        repos = self.repos()
        if alias not in repos:
            raise HomeRepoError(f"Unknown repo alias '{alias}'. Known: {sorted(repos)}")
        return {"alias": alias, **repos[alias]}

    def organization_url(self) -> str:
        return self.settings.ado_org_url or str(self.load_yaml("config/repos.yaml").get("organization_url", "")).rstrip(
            "/"
        )

    # ----------------------------------------------------------- instructions
    def read_instructions(self, agent_name: str) -> str:
        parts: list[str] = []
        global_md = self.path / "AGENTS.md"
        if global_md.exists():
            parts.append(global_md.read_text(encoding="utf-8"))
        agent_md = self.path / "agents" / agent_name / "AGENTS.md"
        if agent_md.exists():
            parts.append(agent_md.read_text(encoding="utf-8"))
        else:
            log_warning(f"No agents/{agent_name}/AGENTS.md in home repo")
        return "\n\n---\n\n".join(parts)

    # ----------------------------------------------------------------- skills
    def skills_for(self, agent_name: str) -> Skills | None:
        if not self.agent_config(agent_name).get("skills"):
            return None
        skills = Skills(loaders=[HomeRepoSkillLoader(self, agent_name)])
        self._skills.add(skills)
        return skills

    def reload_skills(self) -> int:
        count = 0
        for skills in list(self._skills):
            skills.reload()
            count += 1
        return count

    def reload(self) -> dict[str, Any]:
        revision = self.sync()
        reloaded = self.reload_skills()
        return {"revision": revision, "skills_objects_reloaded": reloaded}


class HomeRepoSkillLoader(SkillLoader):
    """Loads only the skills listed for ``agent_name`` in ``config/agents.yaml``.

    The list is re-read on every ``load()`` so ``Skills.reload()`` picks up
    newly assigned skills without a restart.
    """

    def __init__(self, home_repo: HomeRepo, agent_name: str):
        self.home_repo = home_repo
        self.agent_name = agent_name

    def load(self) -> list[Skill]:
        names = self.home_repo.agent_config(self.agent_name).get("skills", []) or []
        loaded: list[Skill] = []
        for name in names:
            folder = self.home_repo.skills_dir / name
            if not (folder / "SKILL.md").exists():
                log_warning(f"Skill '{name}' for agent '{self.agent_name}' not found in home repo")
                continue
            loaded.extend(LocalSkills(str(folder)).load())
        return loaded

    def __repr__(self) -> str:
        return f"HomeRepoSkillLoader(agent={self.agent_name!r})"


_home_repo: HomeRepo | None = None


def get_home_repo() -> HomeRepo:
    global _home_repo
    if _home_repo is None:
        _home_repo = HomeRepo()
        _home_repo.ensure_ready()
    return _home_repo


def reset_home_repo() -> None:
    """Test helper."""
    global _home_repo
    _home_repo = None
