import pytest

from core.home_repo import get_home_repo
from core.models import build_model, get_embedder, get_model


def test_instructions_merge_global_and_agent(settings_env):
    text = get_home_repo().read_instructions("coding")
    assert "全域規則" in text and "Coding Agent" in text


def test_instructions_hot_reload(settings_env):
    hr = get_home_repo()
    (settings_env / "agents" / "coding" / "AGENTS.md").write_text("NEW RULES", encoding="utf-8")
    assert "NEW RULES" in hr.read_instructions("coding")


def test_skills_filtered_per_agent_and_reloadable(settings_env):
    hr = get_home_repo()
    skills = hr.skills_for("tester")
    assert sorted(skills.get_skill_names()) == ["ado-pull-request", "test-runner"]

    cfg = settings_env / "config" / "agents.yaml"
    cfg.write_text(
        cfg.read_text(encoding="utf-8").replace("skills: [test-runner, ado-pull-request]", "skills: [test-runner]"),
        encoding="utf-8",
    )
    assert hr.reload()["skills_objects_reloaded"] >= 1
    assert skills.get_skill_names() == ["test-runner"]


def test_agent_without_skills_returns_none(settings_env):
    assert get_home_repo().skills_for("does-not-exist") is None


def test_unknown_repo_alias(settings_env):
    with pytest.raises(Exception, match="Unknown repo alias"):
        get_home_repo().repo("nope")


@pytest.mark.parametrize(
    "profile,cls",
    [
        ({"provider": "openai_like", "id": "m", "base_url": "http://x/v1"}, "OpenAILike"),
        ({"provider": "azure_openai", "id": "m", "endpoint": "https://a", "api_key": "k"}, "AzureOpenAI"),
        ({"provider": "anthropic", "id": "claude", "api_key": "k"}, "Claude"),
    ],
)
def test_build_model_providers(profile, cls):
    assert type(build_model(profile)).__name__ == cls


def test_model_profile_reads_env(settings_env, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.local/v1")
    model = get_model("coder")
    assert model.base_url == "http://llm.local/v1"
    assert get_embedder().dimensions == 1536


def test_unknown_provider():
    with pytest.raises(Exception, match="Unsupported"):
        build_model({"provider": "x", "id": "m"})
