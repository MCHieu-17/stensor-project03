"""Environment-driven settings shared by agent services."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    internal_token: str = "dev-internal-token"
    storage_root: Path = Path("/storage")
    event_timeout_sec: float = 5.0
    max_finished_tasks: int = 1000
    mock_agents: bool = False


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    openai_api_key: str = ""
    openai_base_url: str | None = None
    openai_model: str = "gpt-4.1"
    openai_json_mode: str = "json_object"  # json_object | none
    openai_timeout_ms: int = 180_000


@lru_cache
def get_settings() -> AgentSettings:
    return AgentSettings()
