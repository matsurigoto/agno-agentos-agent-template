"""Build Agno models / embedders from ``config/models.yaml`` in the home repo.

Secrets are never stored in the home repo; profiles reference env var *names*
(``api_key_env``, ``base_url_env`` ...).
"""

from __future__ import annotations

import os
from typing import Any

from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.models.base import Model

from core.home_repo import HomeRepo, HomeRepoError, get_home_repo


def _env(profile: dict[str, Any], key: str) -> str | None:
    """Resolve ``<key>`` directly or via ``<key>_env``."""
    if profile.get(key):
        return str(profile[key])
    env_name = profile.get(f"{key}_env")
    return os.getenv(env_name) if env_name else None


def build_model(profile: dict[str, Any]) -> Model:
    provider = profile.get("provider", "openai_like")
    model_id = profile["id"]
    extra = profile.get("params", {}) or {}

    if provider == "openai":
        from agno.models.openai import OpenAIChat

        return OpenAIChat(id=model_id, api_key=_env(profile, "api_key"), base_url=_env(profile, "base_url"), **extra)
    if provider == "openai_like":
        from agno.models.openai.like import OpenAILike

        return OpenAILike(
            id=model_id,
            api_key=_env(profile, "api_key") or "not-set",
            base_url=_env(profile, "base_url"),
            **extra,
        )
    if provider == "azure_openai":
        from agno.models.azure import AzureOpenAI

        return AzureOpenAI(
            id=model_id,
            azure_deployment=profile.get("deployment", model_id),
            azure_endpoint=_env(profile, "endpoint"),
            api_key=_env(profile, "api_key"),
            api_version=profile.get("api_version", "2024-10-21"),
            **extra,
        )
    if provider == "anthropic":
        from agno.models.anthropic import Claude

        return Claude(id=model_id, api_key=_env(profile, "api_key"), **extra)
    raise HomeRepoError(f"Unsupported model provider '{provider}'")


def get_model(name: str | None = None, home_repo: HomeRepo | None = None) -> Model:
    hr = home_repo or get_home_repo()
    cfg = hr.load_yaml("config/models.yaml")
    profiles = cfg.get("models", {}) or {}
    profile_name = name or cfg.get("default", "default")
    if profile_name not in profiles:
        raise HomeRepoError(f"Model profile '{profile_name}' not found in config/models.yaml")
    return build_model(profiles[profile_name])


def get_embedder(home_repo: HomeRepo | None = None) -> OpenAIEmbedder:
    hr = home_repo or get_home_repo()
    profile = hr.load_yaml("config/models.yaml").get("embedder", {}) or {}
    return OpenAIEmbedder(
        id=profile.get("id", "text-embedding-3-small"),
        dimensions=int(profile.get("dimensions", 1536)),
        api_key=_env(profile, "api_key") or "not-set",
        base_url=_env(profile, "base_url"),
    )
