"""Default narration voice + proxy to the TTS tool (catalog and preview clips)."""

import httpx
from core.errors import DomainError
from django.conf import settings

from ..models import VoiceSetting


def _auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.TTS_TOKEN}"}


def get_setting() -> dict:
    return VoiceSetting.current().snapshot()


def save_setting(provider: str, engine: str, voice: str, speed: float) -> dict:
    if provider == "local":
        catalog = fetch_catalog()
        if catalog is not None:
            found = _find(catalog, engine, voice)
            if found is None:
                raise DomainError(f'Giọng "{voice}" không hợp lệ cho engine "{engine}".')
            if not found.get("available", True):
                raise DomainError(found.get("reason") or f'Engine "{engine}" hiện không khả dụng.')
    obj = VoiceSetting.current()
    obj.provider, obj.engine, obj.voice, obj.speed = provider, engine, voice, speed
    obj.save()
    return obj.snapshot()


def _find(catalog: dict, engine: str, voice: str) -> dict | None:
    for item in catalog.get("engines", []):
        if item.get("id") == engine:
            if voice not in {v.get("id") for v in item.get("voices", [])}:
                return None
            return {"available": item.get("available", True), "reason": item.get("reason")}
    return None


def fetch_catalog() -> dict | None:
    """Engines + voices from the TTS tool, or ``None`` when it is offline."""
    try:
        response = httpx.get(f"{settings.TTS_URL}/engines", headers=_auth(), timeout=30)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        return None


def preview_wav(engine: str, voice: str | None, text: str | None, speed: float) -> bytes:
    try:
        response = httpx.post(
            f"{settings.TTS_URL}/preview",
            json={
                "engine": engine,
                "voice": voice,
                "speed": speed,
                **({"text": text} if text else {}),
            },
            headers={"Accept": "audio/wav", **_auth()},
            timeout=600,
        )
    except httpx.HTTPError as exc:
        raise DomainError(f"Không kết nối được TTS: {exc}") from exc
    if response.status_code >= 400:
        raise DomainError(f"TTS {response.status_code}: {response.text[:300]}")
    return response.content
