import json

import httpx
import pytest
import yaml

from tests.conftest import git
from tools.azure_devops import AzureDevOpsClient, AzureDevOpsTools


def _add_repo(home, alias, url):
    f = home / "config" / "repos.yaml"
    data = yaml.safe_load(f.read_text(encoding="utf-8"))
    data["repos"][alias] = {"project": "Proj", "repository": "demo", "default_branch": "main", "url": str(url)}
    f.write_text(yaml.safe_dump(data), encoding="utf-8")


@pytest.fixture
def recorded():
    return []


@pytest.fixture
def client(recorded):
    def handler(request: httpx.Request) -> httpx.Response:
        recorded.append(request)
        if request.url.path.endswith("/pullrequests") and request.method == "POST":
            return httpx.Response(201, json={"pullRequestId": 42})
        if "/pullrequests/7" in request.url.path:
            return httpx.Response(200, json={"pullRequestId": 7, "sourceRefName": "refs/heads/agent/feature"})
        if request.url.path.endswith("/threads"):
            return httpx.Response(200, json={"id": 99})
        return httpx.Response(404, text="not found")

    return AzureDevOpsClient(
        "https://dev.azure.com/contoso", "secret-pat", http=httpx.Client(transport=httpx.MockTransport(handler))
    )


def make_tools(tmp_path, client, allowed=("demo",)):
    from core.home_repo import get_home_repo

    return AzureDevOpsTools(
        workspace=tmp_path / "ws" / "s1", allowed_repos=list(allowed), home_repo=get_home_repo(), client=client
    )


def test_full_flow_clone_branch_commit_push_pr(settings_env, bare_repo, tmp_path, client, recorded):
    _add_repo(settings_env, "demo", bare_repo)
    tools = make_tools(tmp_path, client)

    assert "Cloned 'demo'" in tools.clone_repository("demo")
    assert "Error" in tools.create_branch("feature/no-prefix")
    assert "Created" in tools.create_branch("agent/add-file")
    (tools.workspace / "new.txt").write_text("hello", encoding="utf-8")
    assert "Pushed" in tools.commit_and_push("feat: add file")
    assert "agent/add-file" in git(f"--git-dir={bare_repo}", "branch", "--list", "agent/add-file")

    result = json.loads(tools.create_pull_request("feat: add file", "desc"))
    assert result["pull_request_id"] == 42 and result["draft"] is True
    assert result["url"].endswith("/Proj/_git/demo/pullrequest/42")
    body = json.loads(recorded[-1].content)
    assert body["sourceRefName"] == "refs/heads/agent/add-file"
    assert body["targetRefName"] == "refs/heads/main"
    assert body["isDraft"] is True
    assert recorded[-1].headers["Authorization"].startswith("Basic ")

    assert "thread 99" in tools.comment_on_pull_request(42, "report")


def test_refuses_default_branch_and_unlisted_repo(settings_env, bare_repo, tmp_path, client):
    _add_repo(settings_env, "demo", bare_repo)
    tools = make_tools(tmp_path, client)
    assert "not allowed" in tools.clone_repository("backend")
    tools.clone_repository("demo")
    assert tools.commit_and_push("x").startswith("Error")  # on main
    tools.branch_prefix = ""
    assert "default branch" in tools.create_branch("main")


def test_checkout_pull_request(settings_env, bare_repo, tmp_path, client):
    _add_repo(settings_env, "demo", bare_repo)
    # create the PR source branch on the remote
    seed = tmp_path / "seed"
    git("clone", str(bare_repo), str(seed))
    git("checkout", "-b", "agent/feature", cwd=seed)
    git("push", "origin", "agent/feature", cwd=seed)

    tools = make_tools(tmp_path, client)
    assert "agent/feature" in tools.checkout_pull_request("demo", 7)


def test_list_repositories_hides_url(settings_env, bare_repo, tmp_path, client):
    _add_repo(settings_env, "demo", bare_repo)
    data = json.loads(make_tools(tmp_path, client).list_repositories())
    assert [r["alias"] for r in data] == ["demo"]
    assert "url" not in data[0]


def test_http_errors_redact_pat(recorded):
    c = AzureDevOpsClient(
        "https://dev.azure.com/x",
        "secret-pat",
        http=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, text="bad secret-pat"))),
    )
    with pytest.raises(Exception) as e:
        c.get_pull_request("p", "r", 1)
    assert "secret-pat" not in str(e.value)
