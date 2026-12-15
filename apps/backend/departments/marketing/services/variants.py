"""Plan variants are stored as JSON exactly as the planner wrote them.

Plans saved before captions became per-platform carry one ``caption`` + ``hashtags`` (and, before
that, a ``platform``). ``with_captions`` upgrades those on the way out so the API, the web UI and
the publisher only ever deal with ``captions``.
"""

from __future__ import annotations

from typing import Any

PLATFORMS = ("tiktok", "reels", "shorts")
PLATFORM_LABEL = {"tiktok": "TikTok", "reels": "Instagram Reels", "shorts": "YouTube Shorts"}
_LEGACY_KEYS = ("caption", "hashtags", "platform")


def with_captions(variant: dict[str, Any]) -> dict[str, Any]:
    if variant.get("captions"):
        return {k: v for k, v in variant.items() if k not in _LEGACY_KEYS}
    platform = variant.get("platform")
    legacy = {
        "platform": platform if platform in PLATFORMS else "tiktok",
        "caption": variant.get("caption", ""),
        "hashtags": variant.get("hashtags", []),
    }
    out = {k: v for k, v in variant.items() if k not in _LEGACY_KEYS}
    out["captions"] = [legacy] if legacy["caption"] else []
    return out
