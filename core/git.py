"""Thin git wrapper that authenticates to Azure DevOps with a PAT without persisting it.

The PAT is passed per command via ``http.extraHeader`` so it is never written to
``.git/config``. This also means an agent running ``git push`` through its shell tool
cannot push on its own: every write to a remote must go through ``AzureDevOpsTools``.
"""

from __future__ import annotations

import base64
import re
import subprocess
from pathlib import Path


class GitError(RuntimeError):
    pass


def _auth_header(pat: str) -> str:
    token = base64.b64encode(f":{pat}".encode()).decode()
    return f"AUTHORIZATION: Basic {token}"


def redact(text: str, pat: str | None) -> str:
    if not text:
        return text
    if pat:
        text = text.replace(pat, "***")
        text = text.replace(base64.b64encode(f":{pat}".encode()).decode(), "***")
    return re.sub(r"(https?://)[^/@\s]+@", r"\1***@", text)


def run_git(
    args: list[str],
    cwd: Path | None = None,
    pat: str | None = None,
    timeout: int = 600,
) -> str:
    cmd = ["git"]
    if pat:
        cmd += ["-c", f"http.extraHeader={_auth_header(pat)}"]
    cmd += args
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        raise GitError(f"git {args[0]} timed out after {timeout}s") from e
    if result.returncode != 0:
        msg = redact((result.stderr or result.stdout).strip(), pat)
        raise GitError(f"git {args[0]} failed: {msg}")
    return result.stdout.strip()


def clone_or_update(url: str, dest: Path, branch: str, pat: str | None = None) -> str:
    """Clone ``url`` into ``dest`` or hard-reset an existing clone to ``origin/<branch>``.

    Returns the HEAD commit sha.
    """
    if (dest / ".git").exists():
        run_git(["fetch", "--prune", "origin", branch], cwd=dest, pat=pat)
        run_git(["checkout", "-B", branch, f"origin/{branch}"], cwd=dest)
        run_git(["reset", "--hard", f"origin/{branch}"], cwd=dest)
        run_git(["clean", "-fdx"], cwd=dest)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        run_git(["clone", "--branch", branch, url, str(dest)], pat=pat)
    return run_git(["rev-parse", "HEAD"], cwd=dest)
