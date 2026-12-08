"""Boot the real AgentOS app without a database or LLM.

PgVector.exists is stubbed so Knowledge() does not try to create the table at import time.
"""

import importlib
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def app_module(settings_env, monkeypatch):
    from agno.vectordb.pgvector import PgVector

    monkeypatch.setattr(PgVector, "exists", lambda self: True)
    from core.wiki import get_wiki_knowledge

    get_wiki_knowledge.cache_clear()
    sys.modules.pop("app.main", None)
    return importlib.import_module("app.main")


def test_agentos_registers_agents_and_workflows(app_module):
    os_ = app_module.agent_os
    assert {a.id for a in os_.agents} == {"wiki-ingest", "wiki-query", "coding-agent", "test-agent"}
    assert {w.id for w in os_.workflows} == {"wiki-compile", "code-and-test"}


def test_admin_requires_token(app_module):
    client = TestClient(app_module.app)
    assert client.get("/admin/home-repo").status_code == 401
    resp = client.get("/admin/home-repo", headers={"X-Admin-Token": "admin-token"})
    assert resp.status_code == 200
    assert client.post("/admin/home-repo/reload", headers={"X-Admin-Token": "admin-token"}).status_code == 200


def test_agent_wiring(app_module, settings_env):
    agents = {a.id: a for a in app_module.agent_os.agents}
    coding = agents["coding-agent"]
    assert "Coding Agent" in coding.instructions()
    assert "code-change" in coding.skills.get_skill_names()

    tools = coding.tools(SimpleNamespace(session_id="s-1"))
    names = {t.name for t in tools}
    assert {"azure_devops", "coding_tools"} <= names
    ado = next(t for t in tools if t.name == "azure_devops")
    assert ado.allowed_repos == ["backend"]
    assert "s-1" in str(ado.workspace)
