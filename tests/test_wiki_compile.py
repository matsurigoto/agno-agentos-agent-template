from types import SimpleNamespace

import httpx
import yaml

from tests.conftest import git


def test_wiki_compile_prepare_and_publish(settings_env, bare_repo, monkeypatch):
    import tools.azure_devops as ado_mod
    from workflows import wiki_compile

    repos = settings_env / "config" / "repos.yaml"
    data = yaml.safe_load(repos.read_text(encoding="utf-8"))
    data["repos"]["wiki"]["url"] = str(bare_repo)
    repos.write_text(yaml.safe_dump(data), encoding="utf-8")

    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(201, json={"pullRequestId": 5})

    real_client = ado_mod.AzureDevOpsClient
    monkeypatch.setattr(
        ado_mod,
        "AzureDevOpsClient",
        lambda org, pat: real_client(org, pat, http=httpx.Client(transport=httpx.MockTransport(handler))),
    )

    ctx = SimpleNamespace(session_id="wf-1", session_state={})
    out = wiki_compile.prepare(SimpleNamespace(input="focus on APIs"), ctx)
    assert out.success is not False and not out.stop
    assert ctx.session_state["pending_raw_files"] == ["raw/2026-01-01-first.md"]

    ws = wiki_compile._workspace(ctx)
    (ws / "wiki").mkdir(exist_ok=True)
    (ws / "wiki" / "index.md").write_text("# Index\n", encoding="utf-8")

    out = wiki_compile.publish(SimpleNamespace(get_step_content=lambda name: "all good"), ctx)
    assert out.success, out.content
    assert "pull_request_id" in out.content
    assert "all good" in requests[-1].content.decode()
    assert "wiki-compile" in git(f"--git-dir={bare_repo}", "branch", "--list", "agent/wiki-compile-*")
    assert "raw/2026-01-01-first.md" in (ws / "wiki" / ".compiled.json").read_text(encoding="utf-8")
