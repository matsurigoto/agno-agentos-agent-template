"""Scaffold a new agent.

Creates:
  * agents/<module>.py                         (from templates/agent/<kind>.py.tmpl)
  * registry entries in agents/__init__.py     (import + factory)
  * <home-repo>/agents/<name>/AGENTS.md         (instructions stub)
  * <home-repo>/config/agents.yaml entry        (model / skills / repos)
  * <home-repo>/skills/<skill>/SKILL.md         (stub for each skill that does not exist yet)

Examples:
  python scripts/new_agent.py release-notes --description "Writes release notes" --skills release-notes
  python scripts/new_agent.py lint-fixer --kind repo --repos backend --skills code-change,test-runner --shell
  python scripts/new_agent.py doc-reader --kind repo --repos backend --read-only --home-repo ../agent-home
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
IMPORT_MARKER = "# <new-agent-import>"
FACTORY_MARKER = "    # <new-agent-factory>"


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _title(name: str) -> str:
    return " ".join(p.capitalize() for p in name.split("-"))


def scaffold(args: argparse.Namespace, root: Path = ROOT) -> list[Path]:
    name = args.name
    if not NAME_RE.match(name) or len(name) > 64:
        raise SystemExit(f"Agent name must be kebab-case (e.g. release-notes), got '{name}'")
    module = name.replace("-", "_")
    display = args.display_name or _title(name)
    description = (args.description or f"TODO: describe {display}").replace('"', "'")
    home = Path(args.home_repo) if Path(args.home_repo).is_absolute() else root / args.home_repo
    skills = _csv(args.skills)
    repos = _csv(args.repos)
    for s in skills:
        if not NAME_RE.match(s):
            raise SystemExit(f"Skill name must be kebab-case, got '{s}'")
    if args.kind == "repo" and not repos:
        raise SystemExit("--kind repo requires --repos (aliases from config/repos.yaml)")

    agent_py = root / "agents" / f"{module}.py"
    agent_md = home / "agents" / name / "AGENTS.md"
    agents_yaml = home / "config" / "agents.yaml"
    existing = (
        (yaml.safe_load(agents_yaml.read_text(encoding="utf-8")) or {}).get("agents", {})
        if agents_yaml.exists()
        else {}
    )
    if agent_py.exists() or name in (existing or {}):
        raise SystemExit(f"Agent '{name}' already exists")

    created: list[Path] = []
    fmt = {
        "name": name,
        "display_name": display,
        "description": description,
        "write": str(not args.read_only),
        "shell": str(args.shell),
    }

    # 1. python module
    tmpl = (root / "templates" / "agent" / f"{args.kind}.py.tmpl").read_text(encoding="utf-8")
    agent_py.write_text(tmpl.format(**fmt), encoding="utf-8")
    created.append(agent_py)

    # 2. registry
    registry = root / "agents" / "__init__.py"
    text = registry.read_text(encoding="utf-8")
    if IMPORT_MARKER not in text or FACTORY_MARKER not in text:
        raise SystemExit("Registry markers not found in agents/__init__.py")
    text = text.replace(IMPORT_MARKER, f"from agents import {module}  # noqa: E402\n{IMPORT_MARKER}", 1)
    text = text.replace(FACTORY_MARKER, f"    {module}.get_agent,\n{FACTORY_MARKER}", 1)
    registry.write_text(text, encoding="utf-8")

    # 3. home repo instructions
    agent_md.parent.mkdir(parents=True, exist_ok=True)
    agent_md.write_text(
        (root / "templates" / "agent" / "AGENTS.md.tmpl").read_text(encoding="utf-8").format(**fmt), encoding="utf-8"
    )
    created.append(agent_md)

    # 4. config/agents.yaml (append text to keep comments)
    entry = {name: {"display_name": display, "description": description, "model": args.model, "skills": skills}}
    if repos:
        entry[name]["repos"] = repos
    block = yaml.safe_dump({"agents": entry}, allow_unicode=True, sort_keys=False, default_flow_style=None)
    body = "\n".join(block.splitlines()[1:])  # drop "agents:" line
    agents_yaml.parent.mkdir(parents=True, exist_ok=True)
    current = agents_yaml.read_text(encoding="utf-8") if agents_yaml.exists() else "agents:\n"
    agents_yaml.write_text(current.rstrip("\n") + "\n\n" + body + "\n", encoding="utf-8")

    # 5. skill stubs
    skill_tmpl = (root / "templates" / "skill" / "SKILL.md.tmpl").read_text(encoding="utf-8")
    for s in skills:
        skill_md = home / "skills" / s / "SKILL.md"
        if not skill_md.exists():
            skill_md.parent.mkdir(parents=True, exist_ok=True)
            skill_md.write_text(skill_tmpl.format(name=s, title=_title(s)), encoding="utf-8")
            created.append(skill_md)
    return created


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name", help="kebab-case agent name, e.g. release-notes")
    p.add_argument("--kind", choices=["basic", "repo"], default="basic", help="repo = clones Azure DevOps repos")
    p.add_argument("--display-name", default="")
    p.add_argument("--description", default="")
    p.add_argument("--model", default="default", help="profile in config/models.yaml")
    p.add_argument("--skills", default="", help="comma separated skill names")
    p.add_argument("--repos", default="", help="comma separated repo aliases (repo kind)")
    p.add_argument("--read-only", action="store_true", help="repo kind: no file edits / push / PR")
    p.add_argument("--shell", action="store_true", help="repo kind: allow run_shell (allowlisted commands)")
    p.add_argument("--home-repo", default="examples/home-repo", help="path to the home repo checkout")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    for path in scaffold(args):
        print(f"created {path}")
    print("updated agents/__init__.py and config/agents.yaml")
    print("Next: fill in AGENTS.md / SKILL.md TODOs, then run: python scripts/validate_home_repo.py && pytest")


if __name__ == "__main__":
    sys.exit(main())
