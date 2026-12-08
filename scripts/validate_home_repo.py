"""Validate a home repo: YAML files, skills, and agent definitions.

  python scripts/validate_home_repo.py                       # examples/home-repo
  python scripts/validate_home_repo.py --home-repo ../agent-home

Exit code 1 when problems are found (use it in the home repo's Azure Pipeline).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from agno.skills.validator import validate_skill_directory

ROOT = Path(__file__).resolve().parent.parent
PROVIDERS = {"openai", "openai_like", "azure_openai", "anthropic"}


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must be a mapping")
    return data


def validate(home: Path) -> list[str]:
    errors: list[str] = []
    try:
        agents = _load(home / "config" / "agents.yaml").get("agents", {}) or {}
        models_cfg = _load(home / "config" / "models.yaml")
        repos = _load(home / "config" / "repos.yaml").get("repos", {}) or {}
    except Exception as e:
        return [f"YAML error: {e}"]

    models = models_cfg.get("models", {}) or {}
    if models_cfg.get("default", "default") not in models:
        errors.append("config/models.yaml: default profile not found in models")
    for mname, profile in models.items():
        if profile.get("provider", "openai_like") not in PROVIDERS:
            errors.append(f"models.{mname}: unknown provider {profile.get('provider')}")
        if any(k in profile for k in ("api_key",)):
            errors.append(f"models.{mname}: do not store api_key in the home repo, use api_key_env")

    skills_dir = home / "skills"
    if skills_dir.exists():
        for folder in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
            for err in validate_skill_directory(folder):
                errors.append(f"skills/{folder.name}: {err}")

    for name, cfg in agents.items():
        cfg = cfg or {}
        if not (home / "agents" / name / "AGENTS.md").exists():
            errors.append(f"agents.{name}: missing agents/{name}/AGENTS.md")
        if cfg.get("model", models_cfg.get("default", "default")) not in models:
            errors.append(f"agents.{name}: unknown model profile {cfg.get('model')}")
        for s in cfg.get("skills", []) or []:
            if not (skills_dir / s / "SKILL.md").exists():
                errors.append(f"agents.{name}: skill '{s}' not found")
        for r in cfg.get("repos", []) or []:
            if r not in repos:
                errors.append(f"agents.{name}: repo alias '{r}' not in config/repos.yaml")
    return errors


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--home-repo", default=str(ROOT / "examples" / "home-repo"))
    home = Path(p.parse_args(argv).home_repo)
    errors = validate(home)
    for e in errors:
        print(f"ERROR {e}")
    print("OK" if not errors else f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
