"""Step 0 of planning: three DIFFERENT angles chosen with the research in view (one small call).

Writing A/B/C blind and in parallel gave overlapping plans, and B was forced to open with a number even
when the research held none (pressure to invent one). Here a cheap call sees the idea, the research
headlines and what was already proposed, and returns three angles: a hook kind AND a story shape each,
so the plans differ in structure, not only in their first line. Both vocabularies come from the format's
``content`` rules. Any failure falls back to the rule-based angles, so this step can only help.
"""

from __future__ import annotations

import logging

from pydantic import Field
from stensor_agent_kit import LLMClient
from stensor_contracts.base import CamelModel, bounded
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.research import ResearchBundle
from stensor_contracts.marketing.video import PlanVariant

from .briefs import PlannerBrief, fallback_briefs, make_brief, usable_hooks

log = logging.getLogger("planner.angles")


class AngleChoice(CamelModel):
    hook_kind: bounded(24, 2)
    shape: bounded(24, 2)
    angle: bounded(160, 8)
    opening: bounded(220, 8)


class AnglePlan(CamelModel):
    angles: list[AngleChoice] = Field(min_length=3, max_length=3)


def _system(profile: FormatProfile, research: ResearchBundle | None) -> str:
    c = profile.content
    hooks = "\n".join(f"- {h.key}: {h.instruction}" for h in usable_hooks(profile, research))
    shapes = "\n".join(f"- {s.key} ({s.label}): {s.outline}. Hợp khi: {s.when}" for s in c.story_shapes)
    return f"""Bạn là trưởng biên tập của kênh video ngắn {c.channel_topic}. Người xem: {c.audience}. Từ một ý tưởng, hãy chọn BA góc tiếp cận KHÁC HẲN nhau cho ba phương án video.

Mỗi góc gồm:
- hookKind: một kiểu mở bài trong danh sách dưới đây; ba góc dùng ba kiểu KHÁC nhau.
- shape: một dáng câu chuyện trong danh sách dưới đây; nên chọn các dáng khác nhau (chỉ lặp khi chủ đề chỉ hợp một dáng).
- angle: hướng đi của cả video, 1 câu.
- opening: câu mở đầu nên nghe như thế nào, 1–2 câu mô tả (chưa phải lời thoại).

KIỂU MỞ BÀI
{hooks}

DÁNG CÂU CHUYỆN
{shapes}

NGUYÊN TẮC
- Mỗi góc phải khai thác một dữ kiện hoặc khía cạnh khác nhau của chủ đề, không chỉ khác cách nói.
- Tránh những góc đã có trong "CÁC PHƯƠNG ÁN ĐÃ CÓ" và làm đúng feedback nếu có.

Chỉ trả về JSON: {{"angles": [{{"hookKind": "...", "shape": "...", "angle": "...", "opening": "..."}}, ... đúng 3 phần tử]}}"""


def _research_headlines(research: ResearchBundle | None) -> str:
    if research is None or not (research.facts or research.numbers):
        return "KHÔNG có dữ liệu tham khảo: chỉ dùng hiểu biết chung, không nêu số liệu."
    lines = [f"Tóm tắt: {research.summary}"] if research.summary else []
    lines += [f"- Dữ kiện: {f.claim} ({f.confidence})" for f in research.facts[:8]]
    lines += [
        f"- Số liệu: {n.value} {n.unit or ''} — {n.context} ({n.confidence})".replace("  ", " ")
        for n in research.numbers[:6]
    ]
    return "\n".join(lines)


def _user(idea: str, research: ResearchBundle | None, feedback: str, previous: list[PlanVariant]) -> str:
    parts = [f"Ý TƯỞNG: {idea}", f"DỮ LIỆU THAM KHẢO\n{_research_headlines(research)}"]
    if previous:
        parts.append(
            "CÁC PHƯƠNG ÁN ĐÃ CÓ (không lặp lại):\n"
            + "\n".join(f"- {v.angle}" + (f" [dáng: {v.shape}]" if v.shape else "") for v in previous[-6:])
        )
    if feedback.strip():
        parts.append(f"FEEDBACK CỦA NGƯỜI DUYỆT (bắt buộc đáp ứng):\n{feedback.strip()}")
    return "\n\n".join(parts)


def _briefs(plan: AnglePlan, profile: FormatProfile, research: ResearchBundle | None) -> tuple[PlannerBrief, PlannerBrief, PlannerBrief] | str:
    """The briefs, or the reason the model's choice cannot be used."""
    hooks = {h.key: h for h in usable_hooks(profile, research)}
    shapes = {s.key: s for s in profile.content.story_shapes}
    chosen = []
    for key, a in zip("ABC", plan.angles, strict=True):
        if a.hook_kind not in hooks:
            return f"kiểu mở bài '{a.hook_kind}' không có hoặc chưa đủ dữ liệu để dùng"
        if a.shape not in shapes:
            return f"dáng câu chuyện '{a.shape}' không có trong luật"
        chosen.append(make_brief(key, hooks[a.hook_kind], shapes[a.shape], a.angle, a.opening))
    if len({a.hook_kind for a in plan.angles}) != 3:
        return "ba góc phải có ba kiểu mở bài khác nhau"
    return chosen[0], chosen[1], chosen[2]


async def choose_angles(
    llm: LLMClient,
    *,
    profile: FormatProfile,
    idea: str,
    research: ResearchBundle | None,
    feedback: str = "",
    previous: list[PlanVariant] | None = None,
) -> tuple[tuple[PlannerBrief, PlannerBrief, PlannerBrief], str | None]:
    """Returns (briefs, note). ``note`` explains a fallback; it is None when the model chose."""
    try:
        plan = await llm.complete_json(
            label="agent01-angles",
            system=_system(profile, research),
            user=_user(idea, research, feedback, previous or []),
            schema=AnglePlan,
            temperature=0.7,
            max_tokens=900,
        )
        result = _briefs(plan, profile, research)
        if isinstance(result, str):
            return fallback_briefs(profile, research), f"chọn góc: {result}; dùng góc theo luật."
        return result, None
    except Exception as exc:  # noqa: BLE001
        log.warning("không chọn được góc, dùng góc theo luật: %s", str(exc)[:200])
        return fallback_briefs(profile, research), f"chọn góc: dùng góc theo luật ({str(exc)[:120]})."
