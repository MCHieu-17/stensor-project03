"""Post captions (TikTok / Reels / Shorts), written AFTER the editor picked a plan.

Writing nine captions up front for three plans wasted two thirds of them and made caption lint a
frequent reason to repair or drop a plan. Here one small call per CHOSEN plan writes the three.
Captions are a nice-to-have: any failure falls back to plain captions built from the hook, never to a
failed video.
"""

from __future__ import annotations

import logging
import re

from pydantic import Field
from stensor_agent_kit import LLMClient
from stensor_contracts.base import CamelModel
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import (
    PLATFORM_LABEL,
    PLATFORMS,
    PlanVariant,
    PlatformCaption,
)

log = logging.getLogger("producer.captions")

RULES = """CAPTION THEO NỀN TẢNG (cùng một video, mỗi nền tảng một caption riêng)
- Cả 3 caption nói về CÙNG nội dung video nhưng khác giọng và cách kêu gọi; không được copy nguyên văn giữa các nền tảng.
- tiktok: ngắn, đời thường, nói thẳng với người xem, kết bằng lời rủ xem hết hoặc bình luận.
- reels: thân thiện, gợi cảm xúc hoặc sự tò mò, kết bằng lời rủ lưu lại hoặc chia sẻ.
- shorts: súc tích, rõ lợi ích người xem nhận được, kết bằng câu hỏi hoặc lời mời theo dõi kênh.
- Hashtag là danh sách riêng của từng nền tảng (không viết hashtag trong caption); chọn hashtag chủ đề, đừng nhồi hashtag chung chung.
- Chỉ nhắc điều có trong video; không thêm số liệu mới."""

_TAIL = {
    "tiktok": "Xem hết rồi bình luận cho mình biết nhé.",
    "reels": "Lưu lại để xem sau nhé.",
    "shorts": "Theo dõi kênh để xem thêm video giải thích.",
}


class CaptionSet(CamelModel):
    captions: list[PlatformCaption] = Field(min_length=3, max_length=3)


def _tags(raw: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for tag in raw:
        cleaned = re.sub(r"\s+", "", re.sub(r"^#+", "", tag.strip()))
        if cleaned:
            seen[cleaned] = None
    return list(seen)[:6]


def problems(captions: list[PlatformCaption], profile: FormatProfile) -> list[str]:
    L, found = profile.limits, []
    present = {c.platform for c in captions}
    for p in PLATFORMS:
        if p not in present:
            found.append(f"Thiếu caption cho {PLATFORM_LABEL[p]}.")
    for c in captions:
        name = PLATFORM_LABEL[c.platform]
        words = len(c.caption.split())
        if words > L.post_caption_words_max:
            found.append(f"Caption {name} {words} từ, tối đa {L.post_caption_words_max}.")
        if len(c.caption) > L.post_caption_chars_max:
            found.append(f"Caption {name} {len(c.caption)} ký tự, tối đa {L.post_caption_chars_max}.")
        if "#" in c.caption:
            found.append(f"Caption {name} không được có hashtag trong nội dung.")
        if len(_tags(c.hashtags)) < 3:
            found.append(f"Caption {name} cần ít nhất 3 hashtag.")
    if len({c.caption for c in captions}) < len(captions):
        found.append("Các caption không được giống hệt nhau.")
    return found


def fallback_captions(variant: PlanVariant, profile: FormatProfile) -> list[PlatformCaption]:
    """Plain captions from the hook; deterministic, always valid."""
    L = profile.limits
    base = " ".join(variant.hook.split())
    out = []
    for platform in PLATFORMS:
        words = f"{base} {_TAIL[platform]}".split()
        text = " ".join(words[: L.post_caption_words_max])[: L.post_caption_chars_max].rstrip()
        out.append(
            PlatformCaption(
                platform=platform, caption=text,
                hashtags=["ai", "congnghe", profile.brand.wordmark.lower().replace(" ", ""), platform],
            )
        )  # fmt: skip
    return out


def _system(profile: FormatProfile) -> str:
    L = profile.limits
    return f"""Bạn viết caption đăng bài cho video ngắn của kênh công nghệ "{profile.brand.wordmark}".

{RULES}

GIỚI HẠN: mỗi caption 25–{L.post_caption_words_max} từ (1–2 câu), tối đa {L.post_caption_chars_max} ký tự; mỗi nền tảng 3–6 hashtag.
Tiếng Việt tự nhiên, không markdown, không emoji.

Chỉ trả về JSON: {{"captions": [{{"platform": "tiktok", "caption": "...", "hashtags": ["..."]}}, {{"platform": "reels", ...}}, {{"platform": "shorts", ...}}]}}"""


def _user(variant: PlanVariant, extra: str = "") -> str:
    chapters = "\n".join(f"- {c.label}: {c.narration}" for c in variant.outline)
    return (
        f"TÊN VIDEO: {variant.title}\nGÓC TIẾP CẬN: {variant.angle}\nHOOK: {variant.hook}\n\n"
        f"NỘI DUNG VIDEO\n{chapters}{extra}\n\nHãy viết đủ 3 caption và trả về JSON đúng shape."
    )


async def write_captions(
    llm: LLMClient | None, variant: PlanVariant, profile: FormatProfile, *, mock: bool = False
) -> list[PlatformCaption]:
    if mock or llm is None:
        return fallback_captions(variant, profile)
    extra = ""
    for attempt in range(2):
        try:
            result = await llm.complete_json(
                label="agent02-captions", system=_system(profile), user=_user(variant, extra),
                schema=CaptionSet, temperature=0.7 if attempt == 0 else 0.5, max_tokens=1500,
            )  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            log.warning("không viết được caption: %s", str(exc)[:200])
            break
        by_platform = {c.platform: c for c in result.captions}
        captions = [
            by_platform[p].model_copy(update={"hashtags": _tags(by_platform[p].hashtags)})
            for p in PLATFORMS
            if p in by_platform
        ]
        found = problems(captions, profile)
        if not found:
            return captions
        extra = "\n\nLẦN TRƯỚC SAI, hãy sửa đúng:\n" + "\n".join(found)
    return fallback_captions(variant, profile)
