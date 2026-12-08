"""Azure DevOps toolkit for Agno agents.

Agno ships GitHub/GitLab-style toolkits but nothing for Azure DevOps, so this
toolkit wraps the Azure DevOps REST API (7.1) plus git (with a per-command PAT
header) behind a small, guarded tool surface:

* the agent can only touch repos listed for it in ``config/agents.yaml``
* repos are cloned into the *session workspace* (one repo per session)
* pushes are only allowed to branches that start with ``branch_prefix``
  (default ``agent/``) -- never to the default branch
* pull requests are created as drafts by default so a human must publish/approve
"""

from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from agno.tools import Toolkit
from agno.utils.log import log_info

from core.git import GitError, redact, run_git
from core.home_repo import HomeRepo, get_home_repo

API_VERSION = "7.1"
META_FILE = "agno-agent-meta.json"
_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")


class AzureDevOpsError(RuntimeError):
    pass


class AzureDevOpsClient:
    """Minimal Azure DevOps REST client (pull requests and PR threads)."""

    def __init__(self, org_url: str, pat: str, http: httpx.Client | None = None):
        if not org_url:
            raise AzureDevOpsError("Azure DevOps organization URL is not configured (ADO_ORG_URL)")
        self.org_url = org_url.rstrip("/")
        self.pat = pat
        token = base64.b64encode(f":{pat}".encode()).decode()
        self.http = http or httpx.Client(timeout=30)
        self.headers = {"Authorization": f"Basic {token}", "Content-Type": "application/json"}

    def _repo_api(self, project: str, repository: str) -> str:
        return f"{self.org_url}/{quote(project)}/_apis/git/repositories/{quote(repository)}"

    def _request(self, method: str, url: str, body: dict | None = None) -> dict[str, Any]:
        resp = self.http.request(method, url, params={"api-version": API_VERSION}, json=body, headers=self.headers)
        if resp.status_code >= 400:
            raise AzureDevOpsError(f"{method} {url} -> {resp.status_code}: {redact(resp.text[:500], self.pat)}")
        return resp.json() if resp.content else {}

    def clone_url(self, project: str, repository: str) -> str:
        return f"{self.org_url}/{quote(project)}/_git/{quote(repository)}"

    def pr_web_url(self, project: str, repository: str, pr_id: int) -> str:
        return f"{self.clone_url(project, repository)}/pullrequest/{pr_id}"

    def create_pull_request(
        self,
        project: str,
        repository: str,
        source_branch: str,
        target_branch: str,
        title: str,
        description: str,
        is_draft: bool = True,
    ) -> dict[str, Any]:
        body = {
            "sourceRefName": f"refs/heads/{source_branch}",
            "targetRefName": f"refs/heads/{target_branch}",
            "title": title[:400],
            "description": description[:4000],
            "isDraft": is_draft,
        }
        return self._request("POST", f"{self._repo_api(project, repository)}/pullrequests", body)

    def get_pull_request(self, project: str, repository: str, pr_id: int) -> dict[str, Any]:
        return self._request("GET", f"{self._repo_api(project, repository)}/pullrequests/{int(pr_id)}")

    def create_thread(self, project: str, repository: str, pr_id: int, content: str) -> dict[str, Any]:
        body = {"comments": [{"parentCommentId": 0, "content": content, "commentType": 1}], "status": 1}
        return self._request("POST", f"{self._repo_api(project, repository)}/pullRequests/{int(pr_id)}/threads", body)


class AzureDevOpsTools(Toolkit):
    def __init__(
        self,
        workspace: Path,
        allowed_repos: list[str] | None = None,
        home_repo: HomeRepo | None = None,
        client: AzureDevOpsClient | None = None,
        branch_prefix: str = "agent/",
        enable_write: bool = True,
        draft_pull_requests: bool = True,
        **kwargs: Any,
    ):
        self.workspace = Path(workspace)
        self.home_repo = home_repo or get_home_repo()
        self.allowed_repos = allowed_repos
        self.branch_prefix = branch_prefix
        self.draft_pull_requests = draft_pull_requests
        self._client = client
        self.pat = self.home_repo.settings.ado_pat or None

        tools: list = [self.list_repositories, self.clone_repository, self.checkout_pull_request, self.get_pull_request]
        if enable_write:
            tools += [self.create_branch, self.commit_and_push, self.create_pull_request, self.comment_on_pull_request]
        super().__init__(name="azure_devops", tools=tools, **kwargs)

    # ---------------------------------------------------------------- helpers
    @property
    def client(self) -> AzureDevOpsClient:
        if self._client is None:
            self._client = AzureDevOpsClient(self.home_repo.organization_url(), self.home_repo.settings.ado_pat)
        return self._client

    def _repo(self, alias: str) -> dict[str, Any]:
        if self.allowed_repos is not None and alias not in self.allowed_repos:
            raise AzureDevOpsError(f"Repo '{alias}' is not allowed for this agent. Allowed: {self.allowed_repos}")
        return self.home_repo.repo(alias)

    def _clone_url(self, repo: dict[str, Any]) -> str:
        return repo.get("url") or self.client.clone_url(repo["project"], repo["repository"])

    def _meta_path(self) -> Path:
        return self.workspace / ".git" / META_FILE

    def _meta(self) -> dict[str, Any]:
        if not self._meta_path().exists():
            raise AzureDevOpsError("No repository in this workspace yet. Call clone_repository first.")
        return json.loads(self._meta_path().read_text(encoding="utf-8"))

    def _git(self, args: list[str], auth: bool = False) -> str:
        return run_git(args, cwd=self.workspace, pat=self.pat if auth else None)

    def _current_branch(self) -> str:
        return self._git(["rev-parse", "--abbrev-ref", "HEAD"])

    def _check_branch(self, branch: str, repo: dict[str, Any]) -> None:
        if not _BRANCH_RE.match(branch) or ".." in branch or branch.endswith((".lock", "/")):
            raise AzureDevOpsError(f"Invalid branch name '{branch}'")
        if not branch.startswith(self.branch_prefix):
            raise AzureDevOpsError(f"Branch must start with '{self.branch_prefix}' (got '{branch}')")
        if branch == repo.get("default_branch", "main"):
            raise AzureDevOpsError("Refusing to write to the default branch")

    @staticmethod
    def _err(e: Exception) -> str:
        return f"Error: {e}"

    # ------------------------------------------------------------ read tools
    def list_repositories(self) -> str:
        """List the Azure DevOps repositories this agent may work on (alias, project, default branch, commands).

        Returns:
            JSON list of repositories.
        """
        repos = self.home_repo.repos()
        allowed = self.allowed_repos if self.allowed_repos is not None else list(repos)
        out = []
        for alias in allowed:
            if alias in repos:
                r = repos[alias]
                out.append({k: v for k, v in {"alias": alias, **r}.items() if k != "url"})
        return json.dumps(out, ensure_ascii=False, indent=2)

    def clone_repository(self, repo_alias: str, branch: str = "") -> str:
        """Clone a repository into the session workspace (or update it if already cloned) and check out a branch.

        Args:
            repo_alias: Alias from list_repositories (e.g. "backend").
            branch: Branch to check out. Defaults to the repo's default branch.

        Returns:
            Status message including the workspace path and HEAD commit.
        """
        try:
            repo = self._repo(repo_alias)
            branch = branch or repo.get("default_branch", "main")
            if (self.workspace / ".git").exists():
                meta = self._meta()
                if meta["alias"] != repo_alias:
                    raise AzureDevOpsError(
                        f"Workspace already holds '{meta['alias']}'. Start a new session for another repo."
                    )
                self._git(["fetch", "--prune", "origin"], auth=True)
                self._git(["checkout", "-B", branch, f"origin/{branch}"])
            else:
                self.workspace.mkdir(parents=True, exist_ok=True)
                if any(self.workspace.iterdir()):
                    raise AzureDevOpsError(f"Workspace {self.workspace} is not empty")
                run_git(["clone", "--branch", branch, self._clone_url(repo), str(self.workspace)], pat=self.pat)
                self._meta_path().write_text(json.dumps(repo, ensure_ascii=False), encoding="utf-8")
            head = self._git(["rev-parse", "--short", "HEAD"])
            log_info(f"Cloned {repo_alias}@{branch} into {self.workspace}")
            return f"Cloned '{repo_alias}' branch '{branch}' at {head} into the workspace root."
        except (AzureDevOpsError, GitError, KeyError) as e:
            return self._err(e)

    def checkout_pull_request(self, repo_alias: str, pull_request_id: int) -> str:
        """Clone a repository and check out the source branch of an existing pull request.

        Args:
            repo_alias: Alias from list_repositories.
            pull_request_id: Azure DevOps pull request id.

        Returns:
            Status message with the checked-out branch.
        """
        try:
            repo = self._repo(repo_alias)
            pr = self.client.get_pull_request(repo["project"], repo["repository"], pull_request_id)
            branch = pr["sourceRefName"].removeprefix("refs/heads/")
            return self.clone_repository(repo_alias, branch)
        except (AzureDevOpsError, KeyError) as e:
            return self._err(e)

    def get_pull_request(self, pull_request_id: int, repo_alias: str = "") -> str:
        """Get title, status, branches and description of a pull request.

        Args:
            pull_request_id: Azure DevOps pull request id.
            repo_alias: Repo alias. Defaults to the repo cloned in this workspace.

        Returns:
            JSON summary of the pull request.
        """
        try:
            repo = self._repo(repo_alias) if repo_alias else self._meta()
            pr = self.client.get_pull_request(repo["project"], repo["repository"], pull_request_id)
            keys = ("pullRequestId", "title", "status", "isDraft", "sourceRefName", "targetRefName", "description")
            return json.dumps({k: pr.get(k) for k in keys}, ensure_ascii=False, indent=2)
        except (AzureDevOpsError, KeyError) as e:
            return self._err(e)

    # ----------------------------------------------------------- write tools
    def create_branch(self, branch_name: str) -> str:
        """Create and check out a new working branch from the current HEAD.

        Args:
            branch_name: Must start with the configured prefix (default "agent/"), e.g. "agent/fix-login-timeout".

        Returns:
            Status message.
        """
        try:
            self._check_branch(branch_name, self._meta())
            self._git(["checkout", "-b", branch_name])
            return f"Created and checked out branch '{branch_name}'."
        except (AzureDevOpsError, GitError) as e:
            return self._err(e)

    def commit_and_push(self, commit_message: str) -> str:
        """Stage all changes in the workspace, commit them and push the current branch to Azure DevOps.

        Args:
            commit_message: Conventional commit message, e.g. "fix(auth): handle token timeout".

        Returns:
            Status message with the pushed commit sha.
        """
        try:
            meta = self._meta()
            branch = self._current_branch()
            self._check_branch(branch, meta)
            self._git(["add", "-A"])
            if not self._git(["status", "--porcelain"]):
                return "Nothing to commit."
            name = os.getenv("AGENT_GIT_NAME", "Agno Agent")
            email = os.getenv("AGENT_GIT_EMAIL", "agno-agent@noreply.local")
            self._git(["-c", f"user.name={name}", "-c", f"user.email={email}", "commit", "-m", commit_message])
            self._git(["push", "-u", "origin", branch], auth=True)
            sha = self._git(["rev-parse", "--short", "HEAD"])
            return f"Pushed {sha} to '{branch}'."
        except (AzureDevOpsError, GitError) as e:
            return self._err(e)

    def create_pull_request(self, title: str, description: str, target_branch: str = "") -> str:
        """Open a pull request from the current (already pushed) branch.

        Args:
            title: PR title.
            description: Markdown description: what changed, why, how it was tested.
            target_branch: Target branch. Defaults to the repo's default branch.

        Returns:
            JSON with the pull request id and URL.
        """
        try:
            meta = self._meta()
            source = self._current_branch()
            self._check_branch(source, meta)
            target = target_branch or meta.get("default_branch", "main")
            pr = self.client.create_pull_request(
                meta["project"], meta["repository"], source, target, title, description, self.draft_pull_requests
            )
            pr_id = pr.get("pullRequestId")
            url = self.client.pr_web_url(meta["project"], meta["repository"], pr_id)
            return json.dumps({"pull_request_id": pr_id, "url": url, "draft": self.draft_pull_requests})
        except (AzureDevOpsError, GitError, KeyError) as e:
            return self._err(e)

    def comment_on_pull_request(self, pull_request_id: int, comment: str, repo_alias: str = "") -> str:
        """Post a comment thread on a pull request (e.g. a test report or review).

        Args:
            pull_request_id: Azure DevOps pull request id.
            comment: Markdown comment body.
            repo_alias: Repo alias. Defaults to the repo cloned in this workspace.

        Returns:
            Status message.
        """
        try:
            repo = self._repo(repo_alias) if repo_alias else self._meta()
            thread = self.client.create_thread(repo["project"], repo["repository"], pull_request_id, comment)
            return f"Comment posted (thread {thread.get('id')})."
        except (AzureDevOpsError, KeyError) as e:
            return self._err(e)
