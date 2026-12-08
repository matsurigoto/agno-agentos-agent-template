import shutil

from scripts.new_agent import parse_args, scaffold
from scripts.validate_home_repo import validate
from tests.conftest import EXAMPLE_HOME, ROOT


def _fake_root(tmp_path):
    root = tmp_path / "proj"
    shutil.copytree(ROOT / "agents", root / "agents")
    shutil.copytree(ROOT / "templates", root / "templates")
    shutil.copytree(EXAMPLE_HOME, root / "examples" / "home-repo")
    return root


def test_example_home_repo_is_valid():
    assert validate(EXAMPLE_HOME) == []


def test_scaffold_repo_agent(tmp_path):
    root = _fake_root(tmp_path)
    args = parse_args(
        ["lint-fixer", "--kind", "repo", "--repos", "backend", "--skills", "code-change,lint-rules", "--shell"]
    )
    created = scaffold(args, root=root)

    module = root / "agents" / "lint_fixer.py"
    assert module in created
    compile(module.read_text(encoding="utf-8"), "lint_fixer.py", "exec")
    registry = (root / "agents" / "__init__.py").read_text(encoding="utf-8")
    compile(registry, "__init__.py", "exec")
    assert "lint_fixer.get_agent," in registry and "from agents import lint_fixer" in registry
    assert "enable_write=True" in module.read_text(encoding="utf-8")

    home = root / "examples" / "home-repo"
    assert (home / "agents" / "lint-fixer" / "AGENTS.md").exists()
    assert (home / "skills" / "lint-rules" / "SKILL.md").exists()
    assert validate(home) == []


def test_scaffold_rejects_bad_or_duplicate_names(tmp_path):
    root = _fake_root(tmp_path)
    for argv in (["Bad_Name"], ["coding"], ["x", "--kind", "repo"]):
        try:
            scaffold(parse_args(argv), root=root)
        except SystemExit:
            continue
        raise AssertionError(f"expected failure for {argv}")
