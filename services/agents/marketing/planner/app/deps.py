"""Service wiring: one place that builds the LLM client, search provider, cache and ledger."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from stensor_agent_kit import LLMClient, get_settings

from .research.cache import ResearchCache
from .research.collect import Researcher
from .research.search import TavilyProvider
from .research.usage import UsageStore
from .settings import PlannerSettings, get_planner_settings


def build_researcher(
    settings: PlannerSettings, llm: LLMClient | None, storage_root: Path
) -> Researcher:
    root = storage_root / "cache" / "research"
    provider = (
        TavilyProvider(
            settings.tavily_api_key.strip(),
            depth=settings.tavily_search_depth,
            max_results=settings.tavily_max_results,
            timeout_sec=settings.research_timeout_ms / 1000,
        )
        if settings.search_configured
        else None
    )
    return Researcher(
        settings, llm, provider, ResearchCache(root, settings), UsageStore(root / "usage.json", settings.tz)
    )


@lru_cache
def get_llm() -> LLMClient:
    return LLMClient(log_dir=get_settings().storage_root / "logs" / "llm" / "planner")


@lru_cache
def get_researcher() -> Researcher:
    return build_researcher(get_planner_settings(), get_llm(), get_settings().storage_root)
