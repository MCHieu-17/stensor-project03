"""Service wiring."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import httpx
from stensor_agent_kit import LLMClient, Storage, ToolClient, get_settings

from .settings import ProducerSettings, get_producer_settings
from .voice.tts import Synthesizer


@dataclass
class Deps:
    settings: ProducerSettings
    storage: Storage
    llm: LLMClient | None  # None in mock mode: nothing may call a model
    renderer: ToolClient
    tts: ToolClient
    http: httpx.AsyncClient  # external APIs (ElevenLabs)
    synthesizer: Synthesizer


def build_deps(
    settings: ProducerSettings,
    storage: Storage,
    llm: LLMClient | None,
    renderer: ToolClient,
    http: httpx.AsyncClient | None = None,
    tts: ToolClient | None = None,
) -> Deps:
    http = http or httpx.AsyncClient()
    tts = tts or ToolClient(settings.tts_url, settings.tts_token)
    synthesizer = Synthesizer(settings, storage, http, tts)
    return Deps(settings, storage, llm, renderer, tts, http, synthesizer)


@lru_cache
def get_deps() -> Deps:
    s, base = get_producer_settings(), get_settings()
    storage = Storage(base.storage_root)
    llm = None if s.mock_agents else LLMClient(log_dir=storage.root / "logs" / "llm" / "producer")
    return build_deps(s, storage, llm, ToolClient(s.renderer_url, s.renderer_token))
