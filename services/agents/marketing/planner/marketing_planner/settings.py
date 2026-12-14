"""Planner configuration (environment variables; secrets come from the shared ``.env``)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class PlannerSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_ignore_empty=True)

    search_provider: str = "tavily"
    tavily_api_key: str = ""
    tavily_search_depth: Literal["basic", "advanced", "fast", "ultra-fast"] = "basic"
    tavily_max_results: int = 6
    research_timeout_ms: int = 15_000
    research_mode: Literal["auto", "off", "required"] = "auto"
    research_max_searches: int = 3
    research_daily_credit_limit: int = 25  # <= 0 means unlimited
    research_cache_ttl_hours: float = 168
    research_news_cache_ttl_hours: float = 24
    research_exclude_domains: str = ""
    mock_agents: bool = False
    tz: str = "Asia/Ho_Chi_Minh"

    @property
    def max_queries(self) -> int:
        return max(1, min(4, self.research_max_searches))

    @property
    def estimated_credits(self) -> int:
        return 2 if self.tavily_search_depth == "advanced" else 1

    @property
    def search_configured(self) -> bool:
        if self.research_mode == "off" or self.mock_agents:
            return False
        return self.search_provider.lower() == "tavily" and bool(self.tavily_api_key.strip())


@lru_cache
def get_planner_settings() -> PlannerSettings:
    return PlannerSettings()
