"""The sound library: background music and sound effects the format may use.

Only files listed in ``storage/audio/manifest.json`` with a clear licence are ever used. An entry
whose licence is missing or marked "CẦN XÁC MINH" is skipped silently by the agents (the user is told
by ``scripts/audio_manifest.py``), so a track of unknown origin can never end up in a published video.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from stensor_agent_kit import Storage
from stensor_contracts.marketing.format import AudioRules
from stensor_contracts.marketing.video import RenderChapter, RenderSfx

MANIFEST = "audio/manifest.json"
UNVERIFIED = "cần xác minh"


@dataclass(frozen=True)
class Track:
    id: str
    file: str  # storage-relative
    tag: str  # mood for bgm, kind for sfx
    license: str


def _usable(entry: dict[str, Any], storage: Storage, tag_key: str) -> Track | None:
    license_text = str(entry.get("license", "")).strip()
    file, tag = str(entry.get("file", "")).strip(), str(entry.get(tag_key, "")).strip().lower()
    if not (license_text and file and tag) or UNVERIFIED in license_text.lower():
        return None
    try:
        if not storage.path(file).is_file():
            return None
    except ValueError:
        return None
    return Track(str(entry.get("id") or file), file, tag, license_text)


class Library:
    def __init__(self, bgm: list[Track], sfx: list[Track]) -> None:
        self.bgm, self.sfx = bgm, sfx

    @classmethod
    def load(cls, storage: Storage) -> Library:
        try:
            raw = json.loads(storage.path(MANIFEST).read_text("utf-8"))
        except (OSError, ValueError):
            return cls([], [])
        bgm = [t for e in raw.get("bgm", []) if isinstance(e, dict) and (t := _usable(e, storage, "mood"))]
        sfx = [t for e in raw.get("sfx", []) if isinstance(e, dict) and (t := _usable(e, storage, "kind"))]
        return cls(bgm, sfx)

    def moods(self, rules: AudioRules) -> list[str]:
        """Moods the format allows AND the library can actually play."""
        have = {t.tag for t in self.bgm}
        return [m for m in rules.bgm.moods if m.lower() in have] if rules.bgm.enabled else []

    def sfx_kinds(self, rules: AudioRules) -> list[str]:
        have = {t.tag for t in self.sfx}
        return [k for k in rules.sfx.kinds if k.lower() in have] if rules.sfx.enabled else []

    def pick_bgm(self, rules: AudioRules, seed: str, mood: str | None = None) -> Track | None:
        """The director's mood (if the format allows it) first, then the format's order; the pick within a
        mood is stable per video."""
        if not rules.bgm.enabled:
            return None
        order = [m for m in rules.bgm.moods if mood and m.lower() == mood.lower()] + list(rules.bgm.moods)
        for mood in order:
            pool = sorted((t for t in self.bgm if t.tag == mood.lower()), key=lambda t: t.id)
            if pool:
                return pool[int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(pool)]
        return None

    def plan_sfx(
        self, rules: AudioRules, chapters: list[RenderChapter], only: list[int] | None = None
    ) -> list[RenderSfx]:
        """A cue on the way into chapters 2…N (or only the ``only`` chapters, 1-based, the director chose),
        spread evenly when the format caps the count."""
        if not rules.sfx.enabled or rules.sfx.max_per_video <= 0 or len(chapters) < 2:
            return []
        track = next((t for kind in rules.sfx.kinds for t in sorted(self.sfx, key=lambda t: t.id) if t.tag == kind.lower()), None)
        if track is None:
            return []
        slots = list(range(1, len(chapters)))
        if only is not None:
            slots = [i for i in slots if i + 1 in set(only)]
            if not slots:
                return []
        cap = rules.sfx.max_per_video
        if len(slots) > cap:
            slots = [slots[round(i * (len(slots) - 1) / max(1, cap - 1))] for i in range(cap)] if cap > 1 else slots[:1]
        return [
            RenderSfx(src=track.file, start_frame=max(0, chapters[i].start_frame - 3), volume=rules.sfx.volume)
            for i in dict.fromkeys(slots)
        ]
