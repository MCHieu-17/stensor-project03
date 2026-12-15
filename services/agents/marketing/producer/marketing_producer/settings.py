"""Producer configuration (environment variables; secrets come from the shared ``.env``)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class ProducerSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_ignore_empty=True)

    tts_url: str = "http://tts:8000"
    renderer_url: str = "http://renderer:8000"
    # Tokens of the tools this agent calls (its own token is AgentSettings.internal_token).
    tts_token: str = "dev-internal-token"
    renderer_token: str = "dev-internal-token"
    mock_agents: bool = False
    mock_tts: bool = False  # silent audio instead of a real voice
    mock_tts_seconds: str = ""  # cap on the silent clip length; part of the cache key like before
    tts_overrides: str = ""  # "GPU=gờ pi diu;AI=ây ai"
    # ElevenLabs (optional second provider)
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = ""
    elevenlabs_model: str = "eleven_v3"
    elevenlabs_output_format: str = "mp3_44100_128"
    elevenlabs_stability: float = 0.5
    elevenlabs_similarity: float = 0.75
    elevenlabs_style: float = 0.05
    elevenlabs_speed: float = 1.0
    # Video
    bgm_file: str = ""  # path inside storage, e.g. "bgm/track.mp3"
    bgm_volume: float = 0.09
    brand_name: str = ""
    format_vision: str = "auto"  # auto | off
    # The director picks scenes with tools, step by step (about 10–20 model calls). "off" goes back to
    # one call that returns every chapter at once: cheaper, less careful.
    director: str = "on"  # on | off
    director_steps_per_chapter: int = 5  # model calls allowed per chapter (plus 10 spare): scene, shots, motion, a look


@lru_cache
def get_producer_settings() -> ProducerSettings:
    return ProducerSettings()
