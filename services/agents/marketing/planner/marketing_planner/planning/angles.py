"""Step 0 of planning: three DIFFERENT angles chosen with the research in view (one small call).

Writing A/B/C blind and in parallel gave overlapping plans, and B was forced to open with a number even
when the research held none (pressure to invent one). Here a cheap call sees the idea, the research
headlines and what was already proposed, and returns three angles whose hooks fit the real data. Any
failure falls back to the fixed angles, so this step can only help.
"""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import Field, model_validator
from stensor_agent_kit import LLMClient
from stensor_contracts.base import CamelModel, bounded
from stensor_contracts.marketing.research import ResearchBundle
from stensor_contracts.marketing.video import PlanVariant

from .briefs import HOOK_KINDS, PlannerBrief, fallback_briefs, has_reliable_number

log = logging.getLogger("planner.angles")

HookKind = Literal["question", "number", "contrast", "story", "myth", "stakes"]


class AngleChoice(CamelModel):
    hook_kind: HookKind
    angle: bounded(160, 8)
    opening: bounded(220, 8)


class AnglePlan(CamelModel):
    angles: list[AngleChoice] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def _distinct(self) -> AnglePlan:
        kinds = [a.hook_kind for a in self.angles]
        if len(set(kinds)) != 3:
            raise ValueError("Ba góc phải có ba kiểu mở bài khác nhau (hookKind).")
        return self


def _system() -> str:
    kinds = "\n".join(f"- {k}: {v}" for k, v in HOOK_KINDS.items())
    return f"""Bạn là trưởng biên tập của kênh video ngắn công nghệ. Từ một ý tưởng, hãy chọn BA góc tiếp cận KHÁC HẲN nhau cho ba phương án video.

Mỗi góc gồm:
- hookKind: một trong các kiểu mở bài dưới đây, ba góc phải dùng ba kiểu khác nhau.
- angle: hướng đi của cả video, 1 câu.
- opening: câu mở đầu nên nghe như thế nào, 1–2 câu mô tả (chưa phải lời thoại).

KIỂU MỞ BÀI
{kinds}

NGUYÊN TẮC
- Chỉ chọn "number" khi danh sách số liệu bên dưới có số đáng tin cậy (high). Không có thì chọn kiểu khác.
- Mỗi góc phải khai thác một dữ kiện hoặc khía cạnh khác nhau của chủ đề, không chỉ khác cách nói.
- Tránh những góc đã có trong "CÁC PHƯƠNG ÁN ĐÃ CÓ" và làm đúng feedback nếu có.

Chỉ trả về JSON: {{"angles": [{{"hookKind": "...", "angle": "...", "opening": "..."}}, ... đúng 3 phần tử]}}"""


def _research_headlines(research: ResearchBundle | None) -> str:
    if research is None or not (research.facts or research.numbers):
        return "KHÔNG có dữ liệu tham khảo: chỉ dùng hiểu biết chung, không chọn kiểu 'number'."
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
            "CÁC PHƯƠNG ÁN ĐÃ CÓ (không lặp lại):\n" + "\n".join(f"- {v.angle}" for v in previous[-6:])
        )
    if feedback.strip():
        parts.append(f"FEEDBACK CỦA NGƯỜI DUYỆT (bắt buộc đáp ứng):\n{feedback.strip()}")
    return "\n\n".join(parts)


def _briefs(plan: AnglePlan) -> tuple[PlannerBrief, PlannerBrief, PlannerBrief]:
    keys = ("A", "B", "C")
    made = [
        PlannerBrief(
            key,  # type: ignore[arg-type]
            f"{HOOK_KINDS[a.hook_kind]}\nHướng đi của video: {a.angle}\nCâu mở nên: {a.opening}",
            a.hook_kind,
            a.angle,
        )
        for key, a in zip(keys, plan.angles, strict=True)
    ]
    return made[0], made[1], made[2]


async def choose_angles(
    llm: LLMClient,
    *,
    idea: str,
    research: ResearchBundle | None,
    feedback: str = "",
    previous: list[PlanVariant] | None = None,
) -> tuple[tuple[PlannerBrief, PlannerBrief, PlannerBrief], str | None]:
    """Returns (briefs, note). ``note`` explains a fallback; it is None when the model chose."""
    try:
        plan = await llm.complete_json(
            label="agent01-angles",
            system=_system(),
            user=_user(idea, research, feedback, previous or []),
            schema=AnglePlan,
            temperature=0.7,
            max_tokens=900,
        )
        if any(a.hook_kind == "number" for a in plan.angles) and not has_reliable_number(research):
            return fallback_briefs(research), "chọn góc: model đòi mở bằng số khi không có số đáng tin, dùng góc mặc định."
        return _briefs(plan), None
    except Exception as exc:  # noqa: BLE001
        log.warning("không chọn được góc, dùng góc mặc định: %s", str(exc)[:200])
        return fallback_briefs(research), f"chọn góc: dùng góc mặc định ({str(exc)[:120]})."
