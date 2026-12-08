import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_HOME = ROOT / "examples" / "home-repo"

os.environ.setdefault("AGNO_TELEMETRY", "false")
os.environ.setdefault("WIKI_SYNC_ON_STARTUP", "false")


def git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def settings_env(tmp_path, monkeypatch):
    """Point settings at a temp copy of the example home repo and reset caches."""
    from core import home_repo as hr_mod
    from core.settings import get_settings

    home = tmp_path / "home"
    shutil.copytree(EXAMPLE_HOME, home)
    monkeypatch.setenv("HOME_REPO_URL", "")
    monkeypatch.setenv("HOME_REPO_LOCAL_PATH", str(home))
    monkeypatch.setenv("WORKSPACE_ROOT", str(tmp_path / "ws"))
    monkeypatch.setenv("WIKI_MIRROR_DIR", str(tmp_path / "mirror"))
    monkeypatch.setenv("ADO_ORG_URL", "https://dev.azure.com/contoso")
    monkeypatch.setenv("ADO_PAT", "secret-pat")
    monkeypatch.setenv("ADMIN_TOKEN", "admin-token")
    get_settings.cache_clear()
    hr_mod.reset_home_repo()
    yield home
    get_settings.cache_clear()
    hr_mod.reset_home_repo()


@pytest.fixture
def bare_repo(tmp_path) -> Path:
    """A local bare git repo with one commit on main, usable as an 'Azure DevOps' remote."""
    src = tmp_path / "src"
    src.mkdir()
    git("init", "-b", "main", cwd=src)
    (src / "README.md").write_text("# demo\n", encoding="utf-8")
    (src / "raw").mkdir()
    (src / "raw" / "2026-01-01-first.md").write_text("first source\n", encoding="utf-8")
    git("add", "-A", cwd=src)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init", cwd=src)
    bare = tmp_path / "remote.git"
    git("clone", "--bare", str(src), str(bare))
    return bare
