"""Per-session workspaces.

Agno's CodingTools / ShellTools are NOT sandboxes: they run on the AgentOS host.
To keep concurrent runs from stepping on each other every session gets its own
directory ``WORKSPACE_ROOT/<agent-or-workflow>/<session_id>``; a repo is cloned
directly into it so shell commands (which always run in ``base_dir``) run at the
repo root. Run AgentOS in a container with no host mounts for real isolation.
"""

from __future__ import annotations

import re
import shutil
import time
from pathlib import Path

from core.settings import get_settings

_SAFE = re.compile(r"[^A-Za-z0-9_.-]")


def _safe(part: str) -> str:
    cleaned = _SAFE.sub("_", part or "default").strip("._")
    return cleaned[:80] or "default"


def workspace_for(owner: str, session_id: str | None, root: Path | None = None) -> Path:
    base = root or get_settings().workspace_root
    path = base / _safe(owner) / _safe(session_id or "no-session")
    path.mkdir(parents=True, exist_ok=True)
    return path


def cleanup_workspaces(max_age_hours: float = 24, root: Path | None = None) -> int:
    """Delete session workspaces not modified for ``max_age_hours``."""
    base = root or get_settings().workspace_root
    if not base.exists():
        return 0
    cutoff = time.time() - max_age_hours * 3600
    removed = 0
    for owner in base.iterdir():
        if not owner.is_dir():
            continue
        for ws in owner.iterdir():
            if ws.is_dir() and ws.stat().st_mtime < cutoff:
                shutil.rmtree(ws, ignore_errors=True)
                removed += 1
    return removed
