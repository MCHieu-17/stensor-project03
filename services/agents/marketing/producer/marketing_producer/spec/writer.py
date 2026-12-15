"""Agent 02 — motion design. The approved narration is copied verbatim; only visuals are new."""

from __future__ import annotations

import logging

from stensor_agent_kit import AgentTaskError, LLMClient
from stensor_contracts.marketing.format import FormatProfile, profile_chapter_chars_cap
from stensor_contracts.marketing.video import Agent02Output, ChapterSpec, PlanVariant, VideoSpec

from ..text import clean_narration
from .lint import lint_spec
from .mock import mock_spec
from .prompts import build_spec_system, build_spec_user

log = logging.getLogger("producer.spec")


async def _ask_model(
    llm: LLMClient, variant: PlanVariant, profile: FormatProfile, feedback: str
) -> Agent02Output:
    user = build_spec_user(variant)
    if feedback.strip():
        user += (
            "\n\nFEEDBACK CHỈNH HÌNH ẢNH TỪ NGƯỜI DUYỆT "
            f"(giữ nguyên lời thoại, chỉ đổi layout/props/highlights):\n{feedback.strip()}"
        )
    out = await llm.complete_json(
        label="agent02-spec",
        system=build_spec_system(profile),
        user=user,
        schema=Agent02Output,
        temperature=0.5,
    )
    if len(out.chapters) != len(variant.outline):
        raise AgentTaskError(
            "spec_invalid", f"Agent 02 trả về {len(out.chapters)} chương, cần {len(variant.outline)}."
        )
    return out


def _assemble(variant: PlanVariant, choices: Agent02Output) -> VideoSpec:
    chapters = []
    for outline, choice in zip(variant.outline, choices.chapters, strict=True):
        narration = clean_narration(outline.narration)
        chapters.append(
            ChapterSpec(
                label=outline.label,
                narration=narration,
                caption=narration,
                highlights=choice.highlights,
                source=outline.source,
                scene=choice.scene,
            )
        )
    return VideoSpec(title=variant.title, chapters=chapters)


async def write_spec(
    llm: LLMClient | None,
    *,
    variant: PlanVariant,
    profile: FormatProfile,
    feedback: str = "",
    mock: bool = False,
) -> VideoSpec:
    """One semantic repair round is attempted when highlights do not match the text."""
    if mock:
        return mock_spec(variant)
    assert llm is not None
    last_errors: list[str] = []
    for _ in range(2):
        spec = _assemble(variant, await _ask_model(llm, variant, profile, feedback))
        last_errors = lint_spec(
            spec, variant.outline, profile_chapter_chars_cap(profile), profile.visual.layout_policy
        )
        if not last_errors:
            return spec
        log.warning("spec lỗi, sửa lại: %s", " ".join(last_errors))
        feedback = (
            f"{feedback}\n\nBản trước mắc các lỗi sau, hãy sửa đúng:\n" + "\n".join(last_errors) + "\n"
            "Lưu ý: mỗi highlight phải là chuỗi con chính xác (giữ nguyên dấu tiếng Việt) của lời thoại "
            "tương ứng. Chỉ sửa những chương bị nêu, giữ nguyên các chương còn lại."
        )
    raise AgentTaskError("spec_invalid", f"Spec không hợp lệ: {' '.join(last_errors)}")
