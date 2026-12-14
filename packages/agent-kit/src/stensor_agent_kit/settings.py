"""Environment-driven settings shared by agent services."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_TOKEN = "dev-internal-token"
PLACEHOLDER_TOKENS = {"", "change-me", DEV_TOKEN}
MIN_TOKEN_LENGTH = 24


def is_weak_token(token: str) -> bool:
    return token.strip() in PLACEHOLDER_TOKENS or len(token.strip()) < MIN_TOKEN_LENGTH


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_ignore_empty=True)

    # This service's own token: callers must present it, and it signs this service's callbacks.
    internal_token: str = DEV_TOKEN
    # Set by docker compose: refuse to start with a missing/placeholder token.
    require_secrets: bool = False
    storage_root: Path = Path("/storage")
    event_timeout_sec: float = 5.0
    max_finished_tasks: int = 1000
    mock_agents: bool = False

    @model_validator(mode="after")
    def _strong_token(self) -> AgentSettings:
        if self.require_secrets and is_weak_token(self.internal_token):
            raise ValueError(
                f"INTERNAL_TOKEN của service này chưa được đặt hoặc còn giá trị mẫu "
                f"(cần >= {MIN_TOKEN_LENGTH} ký tự). Chạy scripts/gen-secrets.sh rồi dán vào .env."
            )
        return self


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_ignore_empty=True)

    openai_api_key: str = ""
    openai_base_url: str | None = None
    openai_model: str = "gpt-4.1"
    openai_json_mode: str = "json_object"  # json_object | none
    openai_timeout_ms: int = 180_000


@lru_cache
def get_settings() -> AgentSettings:
    try:
        return AgentSettings()
    except ValidationError as exc:  # report the problem without echoing any value
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc'])) or 'settings'}: {e['msg']}"
            for e in exc.errors(include_input=False, include_url=False)
        )
        raise RuntimeError(f"Cấu hình agent không hợp lệ — {problems}") from None
