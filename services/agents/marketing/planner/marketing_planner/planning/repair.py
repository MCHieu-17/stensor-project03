"""Targeted fixes: a patch for lint errors, and a one-chapter rewrite for over-budget narration."""

from __future__ import annotations

import logging

from pydantic import Field
from stensor_agent_kit import LLMClient
from stensor_contracts.base import CamelModel, bounded
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.research import ResearchBundle
from stensor_contracts.marketing.video import (
    PLATFORM_LABEL,
    PLATFORMS,
    ChapterOutline,
    PlanVariant,
    PlatformCaption,
)

from ..research.prompt import build_research_block
from ..text import clean_ws, count_words, ends_complete_sentence, has_ellipsis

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
    return f"""Bạn là biên tập viên sửa lỗi cho Agent 01 của kênh công nghệ "{profile.brand.wordmark}".
Bạn nhận một phương án đã viết và danh sách lỗi kỹ thuật. Nhiệm vụ: sửa ĐÚNG các lỗi đó.

NGUYÊN TẮC
- Không đổi góc tiếp cận, hook hay title.
- Giữ nguyên thứ tự và ý chính của từng chương. Chỉ rút gọn hoặc mở rộng câu.
- Mỗi chương {L.narration_words_min}–{L.narration_words_max} từ (chương cuối ≥{L.last_chapter_words_min}), tối đa {L.caption_chars_max} ký tự.
  Đích an toàn: 30 từ và 180 ký tự.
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
      "narration": "lời thoại mới, {L.narration_words_min}–{L.narration_words_max} từ, ≤{L.caption_chars_max} ký tự, câu hoàn chỉnh, không dấu ba chấm",
      "visualIdea": "giữ hoặc sửa ngắn (tuỳ chọn)",
      "source": "giữ hoặc sửa (tuỳ chọn)"
    }}
  ]
}}
"index" là số thứ tự chương (bắt đầu từ 1). Chỉ liệt kê các chương bị lỗi."""


def _research_for_repair(research: ResearchBundle | None, with_data: str, without: str) -> str:
    if research and research.sources:
        return f"\n{with_data}\n{build_research_block(research)}\n"
    return f"\n{without}\n"


def _repair_user(
    variant: PlanVariant, problems: list[str], label: str, research: ResearchBundle | None
) -> str:
    chapters = "\n\n".join(
        f'{i}. [{c.label}] {count_words(c.narration)} từ / {len(c.narration)} ký tự\n"{c.narration}"'
        for i, c in enumerate(variant.outline, 1)
    )
    captions_text = "\n".join(
        f'- {PLATFORM_LABEL[c.platform]} [{c.platform}] ({count_words(c.caption)} từ / '
        f'{len(c.caption)} ký tự): "{c.caption}" | hashtags: {", ".join(c.hashtags)}'
        for c in variant.captions
    )
    ref = _research_for_repair(
        research,
        "THÔNG TIN THAM KHẢO (chỉ dùng dữ kiện dưới đây khi cần sửa lời thoại):",
        "KHÔNG CÓ THÔNG TIN THAM KHẢO: không thêm số liệu hoặc nguồn mới khi sửa.",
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
{ref}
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
    research: ResearchBundle | None = None,
) -> PlanVariant:
    """Rewrite only the fields/chapters that failed the lint."""
    patch = await llm.complete_json(
        label=f"agent01-repair-{label}",
        system=_repair_system(profile),
        user=_repair_user(variant, problems, label, research),
        schema=RepairPatch,
        temperature=0.3,
    )
    return apply_repair_patch(variant, patch)


def _rewrite_system(min_words: int, max_words: int, max_chars: int) -> str:
    safe = min_words + min(2, (max_words - min_words) // 2)
    return f"""Bạn là biên tập viên lời thoại cho video ngắn tiếng Việt.
Nhiệm vụ: viết lại ĐÚNG MỘT chương, chỉ trả về lời thoại mới.

YÊU CẦU BẮT BUỘC
- Độ dài phải nằm trong khoảng {min_words}–{max_words} từ, tính bằng cách tách theo khoảng trắng.
  Không được ít hơn {min_words} từ. Không được nhiều hơn {max_words} từ. Đích an toàn: {safe} từ.
- Tối đa {max_chars} ký tự.
- 1–3 câu hoàn chỉnh, kết thúc bằng dấu chấm, chấm hỏi hoặc chấm than.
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
    profile: FormatProfile,
    research: ResearchBundle | None,
) -> str:
    L = profile.limits
    minimum = L.last_chapter_words_min if index == total - 1 else L.narration_words_min
    source = f"Nguồn được phép nhắc tới: {chapter.source}\n" if chapter.source else ""
    ref = _research_for_repair(
        research,
        "THÔNG TIN THAM KHẢO (chỉ dùng dữ kiện có trong đây, không thêm số mới):",
        "KHÔNG CÓ THÔNG TIN THAM KHẢO: không thêm số liệu hoặc tên nguồn mới.",
    )
    return f"""CHƯƠNG {index + 1}/{total} · nhãn: {chapter.label}
Lời thoại hiện tại ({count_words(chapter.narration)} từ / {len(chapter.narration)} ký tự):
"{chapter.narration}"

{source}{ref}
Hãy viết lại chương này trong khoảng {minimum}–{L.narration_words_max} từ và tối đa {L.caption_chars_max} ký tự. Trả về JSON đúng shape."""


async def rewrite_chapter(
    llm: LLMClient,
    *,
    chapter: ChapterOutline,
    index: int,
    total: int,
    label: str,
    profile: FormatProfile,
    research: ResearchBundle | None = None,
    attempts: int = 4,
) -> str | None:
    """Focused rewrite of one chapter, validated against the word budget before it is accepted.

    A general repair tends to echo the original when many chapters are over budget, so this call
    owns exactly one chapter and feeds the measured error back to the model.
    """
    L = profile.limits
    minimum = L.last_chapter_words_min if index == total - 1 else L.narration_words_min
    maximum, max_chars = L.narration_words_max, L.caption_chars_max
    previous: str | None = None
    feedback = ""

    for _ in range(attempts):
        suffix = f"\n\nLỖI LẦN TRƯỚC:\n{feedback}" if feedback else ""
        previous_block = (
            f'\n\nBẢN BẠN VỪA VIẾT ({count_words(previous)} từ / {len(previous)} ký tự):\n"{previous}"'
            if previous
            else ""
        )
        result = await llm.complete_json(
            label=f"agent01-rewrite-{label}-ch{index + 1}",
            system=_rewrite_system(minimum, maximum, max_chars),
            user=_rewrite_user(chapter, index, total, profile, research) + previous_block + suffix,
            schema=RewriteResult,
            temperature=0.35,
        )
        narration = clean_ws(result.narration)
        words = count_words(narration)
        previous = narration
        if words < minimum:
            feedback = (
                f"Bản vừa rồi có {words} từ, còn thiếu {minimum - words} từ. "
                "Hãy thêm một mệnh đề giải thích ngắn vào bản đó, không thêm ý mới."
            )
        elif words > maximum:
            over = words - maximum
            feedback = (
                f"Bản vừa rồi có {words} từ, vượt {over} từ. Hãy bỏ đúng {over}–{over + 1} từ "
                "khỏi bản đó (ưu tiên mệnh đề phụ) và giữ nguyên phần còn lại."
            )
        elif len(narration) > max_chars:
            feedback = (
                f"Bản vừa rồi có {len(narration)} ký tự, vượt {len(narration) - max_chars} ký tự. "
                "Hãy rút ngắn bản đó."
            )
        elif has_ellipsis(narration) or not ends_complete_sentence(narration):
            feedback = (
                "Bản vừa rồi còn dấu ba chấm hoặc chưa kết thúc bằng dấu câu. "
                "Hãy viết lại thành câu hoàn chỉnh."
            )
        else:
            return narration

    log.warning(
        "không viết lại được chương %d của %s trong ngân sách %d–%d từ.",
        index + 1, label, minimum, maximum,
    )  # fmt: skip
    return None
