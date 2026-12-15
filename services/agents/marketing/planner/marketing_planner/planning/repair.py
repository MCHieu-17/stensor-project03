"""Targeted fixes: a patch for lint errors, and a one-chapter rewrite for over-budget narration."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable

from pydantic import Field
from stensor_agent_kit import LLMClient
from stensor_contracts.base import CamelModel, bounded
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.video import (
    PLATFORM_LABEL,
    PLATFORMS,
    ChapterOutline,
    PlanVariant,
    PlatformCaption,
)

from ..limits import PlanLimits
from ..text import clean_ws, count_words, ends_complete_sentence, has_ellipsis
from .normalize import trim_chapter

log = logging.getLogger("planner.repair")


class ChapterPatch(CamelModel):
    index: int = Field(ge=1, le=12)
    narration: bounded(900, 10)
    visual_idea: bounded(400, 3) | None = None
    source: bounded(200) | None = None


class RepairPatch(CamelModel):
    captions: list[PlatformCaption] | None = Field(default=None, max_length=3)
    why_it_works: bounded(600, 10) | None = None
    chapters: list[ChapterPatch] | None = Field(default=None, max_length=12)


class RewriteResult(CamelModel):
    narration: bounded(900, 10)


def _repair_system(profile: FormatProfile) -> str:
    L = profile.limits
    limits = PlanLimits.from_profile(profile)
    return f"""Bạn là biên tập viên sửa lỗi cho Agent 01 của kênh {profile.content.channel_topic} "{profile.brand.wordmark}".
Bạn nhận một phương án đã viết và danh sách lỗi kỹ thuật. Nhiệm vụ: sửa ĐÚNG các lỗi đó.

NGUYÊN TẮC
- Không đổi góc tiếp cận, hook hay title.
- Giữ nguyên thứ tự và ý chính của từng chương. Chỉ rút gọn hoặc mở rộng câu.
- Chỉ các lỗi trong danh sách là bắt buộc. Độ dài chương quanh {L.narration_words_min}–{L.narration_words_max} từ chỉ là gợi ý; giới hạn cứng: mỗi câu ≤{L.sentence_words_max} từ, mỗi chương ≤{limits.chapter_words_hard_max} từ.
- Mỗi chương phải là câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than.
  Tuyệt đối không dùng dấu ba chấm (...) hoặc (…), không bỏ lửng câu, không cắt giữa ý.
  Nếu chương quá dài, viết lại toàn bộ câu ngắn hơn nhưng giữ đủ ý.
- Mỗi caption 25–40 từ (tối đa {L.post_caption_words_max}), 1–2 câu, không hashtag trong caption; mỗi nền tảng 3–6 hashtag.
- Không markdown, không emoji, không bullet.
- Chỉ trả về các trường cần sửa, không trả lại toàn bộ phương án.

ĐỊNH DẠNG ĐẦU RA (JSON patch)
{{
  "captions": [
    {{"platform": "tiktok | reels | shorts", "caption": "chỉ nền tảng bị lỗi", "hashtags": ["đủ 3–6 hashtag"]}}
  ],
  "whyItWorks": "chỉ khi lỗi",
  "chapters": [
    {{
      "index": 3,
      "narration": "lời thoại mới, câu hoàn chỉnh, không dấu ba chấm, mỗi câu ≤{L.sentence_words_max} từ",
      "visualIdea": "giữ hoặc sửa ngắn (tuỳ chọn)",
      "source": "giữ hoặc sửa (tuỳ chọn)"
    }}
  ]
}}
"index" là số thứ tự chương (bắt đầu từ 1). Chỉ liệt kê các chương bị lỗi."""


NO_NEW_FACTS = "Không thêm số liệu, tên riêng hoặc nguồn mới: chỉ chỉnh độ dài và cách diễn đạt."


def _repair_user(variant: PlanVariant, problems: list[str], label: str) -> str:
    chapters = "\n\n".join(
        f'{i}. [{c.label}] {count_words(c.narration)} từ / {len(c.narration)} ký tự\n"{c.narration}"'
        for i, c in enumerate(variant.outline, 1)
    )
    captions_text = "\n".join(
        f'- {PLATFORM_LABEL[c.platform]} [{c.platform}] ({count_words(c.caption)} từ / '
        f'{len(c.caption)} ký tự): "{c.caption}" | hashtags: {", ".join(c.hashtags)}'
        for c in variant.captions
    )
    return f"""PHƯƠNG ÁN: {label}
Title: {variant.title}
Góc tiếp cận: {variant.angle}
Hook: {variant.hook}
CAPTION HIỆN TẠI:
{captions_text}

LỖI CẦN SỬA
{chr(10).join(f"- {p}" for p in problems)}

CÁC CHƯƠNG HIỆN TẠI
{chapters}

{NO_NEW_FACTS}
Hãy trả về JSON patch chỉ chứa các trường/chương cần sửa."""


def apply_repair_patch(variant: PlanVariant, patch: RepairPatch) -> PlanVariant:
    """Pure: returns a new variant, the input is untouched."""
    update: dict = {}
    if patch.captions:
        by_platform = {c.platform: c for c in variant.captions}
        by_platform.update({c.platform: c for c in patch.captions})
        update["captions"] = [by_platform[p] for p in PLATFORMS if p in by_platform]
    if patch.why_it_works:
        update["why_it_works"] = patch.why_it_works

    outline = [c.model_copy() for c in variant.outline]
    for item in patch.chapters or []:
        if not 1 <= item.index <= len(outline):
            continue
        fields: dict = {"narration": item.narration}
        if item.visual_idea:
            fields["visual_idea"] = item.visual_idea
        if item.source is not None:
            fields["source"] = item.source or None
        outline[item.index - 1] = outline[item.index - 1].model_copy(update=fields)
    return variant.model_copy(update={**update, "outline": outline})


async def repair_variant(
    llm: LLMClient,
    *,
    variant: PlanVariant,
    problems: list[str],
    label: str,
    profile: FormatProfile,
) -> PlanVariant:
    """Rewrite only the fields/chapters that failed the lint."""
    patch = await llm.complete_json(
        label=f"agent01-repair-{label}",
        system=_repair_system(profile),
        user=_repair_user(variant, problems, label),
        schema=RepairPatch,
        temperature=0.3,
    )
    return apply_repair_patch(variant, patch)


def _rewrite_system(min_words: int, max_words: int, max_chars: int, sentence_max: int = 24) -> str:
    safe = min_words + min(2, (max_words - min_words) // 2)
    return f"""Bạn là biên tập viên lời thoại cho video ngắn tiếng Việt.
Nhiệm vụ: viết lại ĐÚNG MỘT chương, chỉ trả về lời thoại mới.

YÊU CẦU BẮT BUỘC
- Độ dài phải nằm trong khoảng {min_words}–{max_words} từ, tính bằng cách tách theo khoảng trắng.
  Không được ít hơn {min_words} từ. Không được nhiều hơn {max_words} từ. Đích an toàn: {safe} từ.
- Tối đa {max_chars} ký tự.
- 1–3 câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than; mỗi câu tối đa {sentence_max} từ (phụ đề hiện từng câu).
- Tuyệt đối không dùng dấu ba chấm (...) hoặc (…), không bỏ lửng câu.
- Giữ nguyên ý chính và thông tin của chương gốc; không thêm số liệu, nguồn hoặc sự kiện mới.
- Giữ thuật ngữ tiếng Anh phổ biến; không markdown, không emoji, không bullet.
- Đếm số từ bằng cách đếm các cụm cách nhau bởi dấu cách. Đừng ước lượng.
- Nếu bản trước chỉ vượt 1–3 từ, hãy bỏ đúng 1–3 từ thay vì viết lại hoàn toàn.

ĐẦU RA
Chỉ trả về JSON: {{"narration":"lời thoại mới"}}"""


def _rewrite_user(
    chapter: ChapterOutline,
    index: int,
    total: int,
    minimum: int,
    maximum: int,
    max_chars: int,
    facts: str = "",
) -> str:
    source = f"Nguồn được phép nhắc tới: {chapter.source}\n" if chapter.source else ""
    if facts:
        source += f"DỮ KIỆN ĐƯỢC PHÉP DÙNG (chỉ những số liệu này):\n{facts}\n"
    return f"""CHƯƠNG {index + 1}/{total} · nhãn: {chapter.label}
Lời thoại hiện tại ({count_words(chapter.narration)} từ / {len(chapter.narration)} ký tự):
"{chapter.narration}"

{source}{NO_NEW_FACTS}
Hãy viết lại chương này trong khoảng {minimum}–{maximum} từ và tối đa {max_chars} ký tự. Trả về JSON đúng shape."""


def _fits_budget(text: str, minimum: int, maximum: int, max_chars: int, sentence_max: int = 999) -> str | None:
    """None when the text is acceptable, otherwise the measured problem to feed back."""
    words = count_words(text)
    if words < minimum:
        return (
            f"Bản vừa rồi có {words} từ, còn thiếu {minimum - words} từ. "
            "Hãy thêm một mệnh đề giải thích ngắn vào bản đó, không thêm ý mới."
        )
    if words > maximum:
        over = words - maximum
        return (
            f"Bản vừa rồi có {words} từ, vượt {over} từ. Hãy bỏ hẳn một mệnh đề phụ hoặc một câu "
            f"ngắn (ít nhất {over} từ) và giữ nguyên phần còn lại."
        )
    if len(text) > max_chars:
        return (
            f"Bản vừa rồi có {len(text)} ký tự, vượt {len(text) - max_chars} ký tự. "
            "Hãy rút ngắn bản đó."
        )
    longest = max((count_words(x) for x in re.split(r"(?<=[.!?])\s+", text) if x), default=0)
    if longest > sentence_max:
        return f"Bản vừa rồi có câu {longest} từ, tối đa {sentence_max} từ mỗi câu. Hãy tách thành hai câu."
    if has_ellipsis(text) or not ends_complete_sentence(text):
        return (
            "Bản vừa rồi còn dấu ba chấm hoặc chưa kết thúc bằng dấu câu. "
            "Hãy viết lại thành câu hoàn chỉnh."
        )
    return None


async def rewrite_chapter(
    llm: LLMClient,
    *,
    chapter: ChapterOutline,
    index: int,
    total: int,
    label: str,
    profile: FormatProfile,
    max_words: int | None = None,
    attempts: int = 3,
    facts: str = "",
    check: Callable[[str], str | None] | None = None,
) -> str | None:
    """Focused rewrite of one chapter, validated against the budget before it is accepted.

    The call owns exactly one chapter and never sees the research (a rewrite must not add facts).
    A model that echoes its previous answer gets a different instruction and a higher temperature,
    and before giving up a whole sentence is dropped by code instead of asking again.
    ``max_words`` tightens the limit when the TOTAL of the plan is what is over budget.
    ``facts`` lists the only data the chapter may quote; ``check`` is an extra rule (returns the problem
    to feed back, or None) that the new text must satisfy besides the budget.
    """
    L = profile.limits
    limits = PlanLimits.from_profile(profile)
    is_last = index == total - 1
    minimum = limits.chapter_words_hard_min
    ask_max = max_words or L.narration_words_max
    accept_max = max_words or limits.chapter_words_hard_max
    max_chars = limits.chapter_chars_hard_max
    previous: str | None = None
    feedback = ""

    for attempt in range(attempts):
        suffix = f"\n\nLỖI LẦN TRƯỚC:\n{feedback}" if feedback else ""
        previous_block = (
            f'\n\nBẢN BẠN VỪA VIẾT ({count_words(previous)} từ / {len(previous)} ký tự):\n"{previous}"'
            if previous
            else ""
        )
        result = await llm.complete_json(
            label=f"agent01-rewrite-{label}-ch{index + 1}",
            system=_rewrite_system(minimum, ask_max, max_chars, L.sentence_words_max),
            user=_rewrite_user(chapter, index, total, minimum, ask_max, max_chars, facts)
            + previous_block
            + suffix,
            schema=RewriteResult,
            temperature=min(1.0, 0.35 + 0.25 * attempt),
        )
        narration = clean_ws(result.narration)
        problem = _fits_budget(narration, minimum, accept_max, max_chars, limits.sentence_words_soft_max)
        if problem is None and check is not None:
            problem = check(narration)
            if problem is not None:
                previous, feedback = narration, problem
                continue
        if problem is None:
            return narration

        # Whole-sentence drop by code: cheaper and surer than asking the model again.
        if not is_last and narration:
            trial = trim_chapter(chapter.model_copy(update={"narration": narration}), False, limits)
            if (
                trial
                and not trial.overflow
                and _fits_budget(trial.chapter.narration, minimum, accept_max, max_chars) is None
            ):
                return trial.chapter.narration

        echoed = narration == previous or narration == clean_ws(chapter.narration)
        previous = narration
        feedback = (
            "Bản này GIỐNG HỆT bản trước nên không có tác dụng. Bắt buộc phải khác: "
            + problem
            if echoed
            else problem
        )

    log.warning(
        "không viết lại được chương %d của %s trong ngân sách %d–%d từ.",
        index + 1, label, minimum, accept_max,
    )  # fmt: skip
    return None
