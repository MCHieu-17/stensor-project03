"""Agent 01: three independent calls (A/B/C), then repair → normalize → lint per variant.

Smaller outputs follow the numeric budget far more reliably than one giant 3-variant call, and one
failure does not destroy the other two plans. A plan is about the video (shared by every platform);
each plan carries one caption per platform.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable

from stensor_agent_kit import LLMClient
from stensor_contracts.marketing import PlanOutput
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.research import ResearchBundle
from stensor_contracts.marketing.video import PlanVariant

from ..limits import PlanLimits
from ..research.sources import apply_source_policy
from ..text import count_words, ends_complete_sentence, has_ellipsis, normalize_hashtags
from .angles import choose_angles
from .briefs import PlannerBrief, fallback_briefs
from .grounding import ground_variant
from .lint import lint_plan, lint_plan_final, split_sentences
from .mock import mock_plans
from .normalize import normalize_plan_variant
from .prompts import build_planner_system, build_planner_user
from .repair import repair_variant, rewrite_chapter

log = logging.getLogger("planner.generate")

MAX_REPAIRS = 3
ProgressFn = Callable[[float, str], Awaitable[None]]


def _trunc(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _is_retryable(error: BaseException) -> bool:
    message = str(error)
    if re.search(r"(^|\s)(401|402|403|404|429)(\s|:)", message):
        return False
    if re.search(r"ECONN|ENOTFOUND|timeout|fetch failed|connect", message, re.I):
        return False
    return bool(re.search(r"json|schema|too big|too small|invalid|hợp lệ|truncat|cut", message, re.I))


async def _generate_variant(
    llm: LLMClient,
    brief: PlannerBrief,
    *,
    idea: str,
    feedback: str,
    previous: list[PlanVariant],
    research: ResearchBundle | None,
    profile: FormatProfile,
    siblings: list[PlannerBrief] | None = None,
    temperature: float = 0.7,
) -> PlanVariant:
    return await llm.complete_json(
        label=f"agent01-plan-{brief.key}",
        system=build_planner_system(bool(research and research.sources), profile),
        user=build_planner_user(
            idea=idea, brief=brief, feedback=feedback, previous=previous, research=research,
            siblings=siblings,
        ),
        schema=PlanVariant,
        temperature=temperature,
    )


async def _generate_with_retry(llm: LLMClient, brief: PlannerBrief, **kw) -> PlanVariant:
    """JSON/schema failures earn one targeted retry; auth/quota/model errors would just repeat."""
    try:
        return await _generate_variant(llm, brief, **kw)
    except Exception as exc:  # noqa: BLE001
        if not _is_retryable(exc):
            raise
        L = kw["profile"].limits
        hint = "\n".join(
            [
                f"Lần trước JSON không hợp lệ: {str(exc)[:400]}",
                f"Hãy trả về DUY NHẤT một JSON object đúng shape, đủ {L.chapters} chương; "
                f"angle ≤{L.angle_chars_max} ký tự, không có trường captions.",
            ]
        )
        log.warning("%s JSON/schema lỗi, thử lại 1 lần.", brief.key)
        feedback = "\n\n".join(p for p in [kw["feedback"].strip(), hint] if p)
        return await _generate_variant(llm, brief, **{**kw, "feedback": feedback}, temperature=0.5)


def chapters_needing_rewrite(variant: PlanVariant, limits: PlanLimits) -> list[int]:
    last = len(variant.outline) - 1
    out = []
    for i, c in enumerate(variant.outline):
        minimum = limits.last_chapter_words_min if i == last else limits.narration_words_min
        words = count_words(c.narration)
        if (
            words < minimum
            or words > limits.narration_words_soft_max
            or len(c.narration) > limits.caption_chars_max
            or has_ellipsis(c.narration)
            or not ends_complete_sentence(c.narration)
            or any(count_words(x) > limits.sentence_words_soft_max for x in split_sentences(c.narration))
        ):
            out.append(i)
    return out


async def prepare_variant(
    llm: LLMClient | None,
    variant: PlanVariant,
    profile: FormatProfile,
    research: ResearchBundle | None = None,
    *,
    label: str = "Phương án",
    tag: str = "plan",
    idea: str = "",
) -> tuple[PlanVariant | None, list[str], list[str]]:
    """Repair chapter by chapter, normalize, ground in the research, lint. Returns (variant|None, failures, adjustments).

    Over-budget narration is always rewritten by the model, never cut deterministically: a
    truncated sentence produces broken audio.
    """
    limits = PlanLimits.from_profile(profile)
    failures: list[str] = []
    adjustments: list[str] = []
    current = variant.model_copy(
        update={
            "captions": [
                c.model_copy(update={"hashtags": normalize_hashtags(c.hashtags)})
                for c in variant.captions
            ]
        }
    )
    repairs = 0

    # 1. Deterministic first: drop whole sentences / fit the total. It costs no tokens.
    # (captions are left to the model: a cut caption reads badly)
    first = normalize_plan_variant(current, limits, trim_captions=False)
    current = first.variant
    adjustments += [f"{label}: {n}" for n in first.notes]

    # 2. The model rewrites only what is still outside the budget, one chapter per call.
    indexes = chapters_needing_rewrite(current, limits)
    if indexes and llm is None:
        failures.append(f"{label}: cần viết lại chương nhưng không có model (chế độ thử nghiệm).")
        return None, failures, adjustments
    for index in indexes:
        assert llm is not None
        try:
            narration = await rewrite_chapter(
                llm, chapter=current.outline[index], index=index,
                total=len(current.outline), label=tag, profile=profile,
            )  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            adjustments.append(
                f"{label}: không viết lại được chương {index + 1} — {_trunc(str(exc), 240)}."
            )
            narration = None
        if not narration:
            adjustments.append(f"{label}: dừng vì không viết lại được chương quá ngân sách.")
            failures.append(
                f"{label}: chương {index + 1} vẫn vượt ngân sách sau khi viết lại; bỏ phương án này "
                "để không đưa câu bị cắt vào video."
            )
            return None, failures, adjustments
        outline = list(current.outline)
        outline[index] = outline[index].model_copy(update={"narration": narration})
        current = current.model_copy(update={"outline": outline})
    if indexes:
        adjustments.append(f"{label}: viết lại {len(indexes)} chương theo ngân sách từ.")

    # 3. The TOTAL decides the video length: tighten the longest chapter until it fits.
    for _ in range(3):
        total = sum(count_words(c.narration) for c in current.outline)
        over = total - limits.narration_words_total_max
        if over <= 0 or llm is None:
            break
        pick = max(
            range(len(current.outline) - 1), key=lambda i: count_words(current.outline[i].narration)
        )
        words = count_words(current.outline[pick].narration)
        target = max(limits.narration_words_min, words - over)
        try:
            narration = await rewrite_chapter(
                llm, chapter=current.outline[pick], index=pick, total=len(current.outline),
                label=tag, profile=profile, max_words=target,
            )  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            adjustments.append(f"{label}: không rút được tổng số từ — {_trunc(str(exc), 200)}.")
            break
        if not narration:
            break
        outline = list(current.outline)
        outline[pick] = outline[pick].model_copy(update={"narration": narration})
        current = current.model_copy(update={"outline": outline})
        adjustments.append(f"{label}: rút chương {pick + 1} ({words} → {count_words(narration)} từ) để vừa tổng.")

    # 4. Remaining lint problems (captions, hashtags, totals) get a patch, not a full rewrite.
    while repairs < MAX_REPAIRS:
        problems = lint_plan(current, limits)
        if not problems or llm is None:
            break
        before = current.model_dump_json()
        try:
            repaired = await repair_variant(
                llm, variant=current, problems=problems, label=tag, profile=profile
            )  # fmt: skip
        except Exception as exc:  # noqa: BLE001
            adjustments.append(
                f"{label}: LLM không sửa được — {_trunc(str(exc), 300)}; dừng để tránh video lỗi."
            )
            break
        repairs += 1
        adjustments.append(f"{label}: sửa {len(problems)} lỗi (vòng {repairs}).")
        if repaired.model_dump_json() == before:
            adjustments.append(f"{label}: model trả lại nội dung cũ; dừng sửa để tránh video lỗi.")
            current = repaired
            break
        current = repaired

    normalized = normalize_plan_variant(current, limits)
    adjustments += [f"{label}: {n}" for n in normalized.notes if f"{label}: {n}" not in adjustments]
    if normalized.overflow_chapters:
        chapters = ", ".join(map(str, normalized.overflow_chapters))
        failures.append(
            f"{label}: chương {chapters} vẫn vượt ngân sách sau khi viết lại; bỏ phương án này "
            "để không đưa câu bị cắt vào video."
        )
        return None, failures, adjustments

    if remaining := lint_plan(normalized.variant, limits):
        failures.append(f"{label}: còn lỗi sau khi sửa — {' '.join(remaining)}")
        return None, failures, adjustments

    grounded, ground_failures, ground_notes = await ground_variant(
        llm, normalized.variant, profile, research, idea, label=label, tag=tag
    )
    adjustments += ground_notes
    if grounded is None:
        return None, [*failures, *ground_failures], adjustments
    if ground_notes and (again := lint_plan(grounded, limits)):
        failures.append(f"{label}: còn lỗi sau khi bỏ số không có nguồn — {' '.join(again)}")
        return None, failures, adjustments

    applied, dropped = apply_source_policy(
        grounded, research, profile.source_policy.max_credited_chapters
    )
    if dropped:
        adjustments.append(f"{label}: bỏ {dropped} nguồn không khớp dữ liệu đã tìm.")

    if final := lint_plan_final(applied, limits):
        failures.append(f"{label}: còn lỗi sau khi sửa — {' '.join(final)}")
        return None, failures, adjustments
    return applied, failures, adjustments


async def _regenerate(
    llm: LLMClient,
    brief: PlannerBrief,
    reasons: list[str],
    *,
    idea: str,
    feedback: str,
    previous: list[PlanVariant],
    research: ResearchBundle | None,
    profile: FormatProfile,
    siblings: list[PlannerBrief] | None = None,
) -> tuple[PlanVariant | None, list[str], list[str]]:
    """A rejected plan is written once more, shorter, instead of leaving the editor with 2 of 3."""
    L = profile.limits
    target = round((L.narration_words_min + L.narration_words_max) / 2 - 3)
    hint = (
        f"Lần viết trước bị loại: {_trunc(' '.join(reasons), 500)}\n"
        f"Lần này viết NGẮN hơn: mỗi chương khoảng {target} từ (tuyệt đối không quá "
        f"{L.narration_words_max}), mỗi chương 2 câu ngắn trọn vẹn."
    )
    merged = "\n\n".join(p for p in [feedback.strip(), hint] if p)
    try:
        variant = await _generate_with_retry(
            llm, brief, idea=idea, feedback=merged, previous=previous, research=research,
            profile=profile, siblings=siblings, temperature=0.8,
        )
    except Exception as exc:  # noqa: BLE001
        return None, [f"{brief.label}: không viết lại được — {_trunc(str(exc), 300)}"], []
    return await prepare_variant(
        llm, variant, profile, research, label=brief.label, tag=brief.tag, idea=idea
    )


async def generate_plans(
    llm: LLMClient | None,
    *,
    idea: str,
    profile: FormatProfile,
    feedback: str = "",
    previous: list[PlanVariant] | None = None,
    research: ResearchBundle | None = None,
    mock: bool = False,
    progress: ProgressFn | None = None,
) -> PlanOutput:
    """Generate A/B/C in parallel, repair each one, normalize, then lint."""
    previous = previous or []

    async def report(fraction: float, message: str) -> None:
        if progress:
            await progress(fraction, message)

    failures: list[str] = []
    adjustments: list[str] = []
    briefs = fallback_briefs(research)
    if mock:
        generated = list(zip(briefs, mock_plans(idea, feedback), strict=False))
    else:
        assert llm is not None, "LLM client required unless mock=True"
        await report(0.05, "Đang chọn 3 góc tiếp cận")
        briefs, note = await choose_angles(
            llm, idea=idea, research=research, feedback=feedback, previous=previous
        )
        if note:
            adjustments.append(note)
        await report(0.15, "Đang viết 3 phương án")
        results = await asyncio.gather(
            *(
                _generate_with_retry(
                    llm, b, idea=idea, feedback=feedback, previous=previous,
                    research=research, profile=profile, siblings=list(briefs),
                )
                for b in briefs
            ),
            return_exceptions=True,
        )  # fmt: skip
        generated = []
        for brief, result in zip(briefs, results, strict=True):
            if isinstance(result, BaseException):
                failures.append(f"{brief.label}: không tạo được — {_trunc(str(result), 400)}")
            else:
                generated.append((brief, result))
    if not generated:
        return PlanOutput(variants=[], failures=failures)

    await report(0.6, "Đang kiểm tra và chuẩn hoá")
    prepared = await asyncio.gather(
        *(
            prepare_variant(llm, v, profile, research, label=b.label, tag=b.tag, idea=idea)
            for b, v in generated
        )
    )
    variants: list[PlanVariant] = []
    rejected: list[tuple[PlannerBrief, list[str]]] = []
    for (brief, _), (variant, item_failures, item_adjustments) in zip(generated, prepared, strict=True):
        adjustments += item_adjustments
        if variant is not None:
            variants.append(variant)
        else:
            rejected.append((brief, item_failures))

    if rejected and llm is not None and not mock:
        await report(0.85, f"Đang viết lại {len(rejected)} phương án bị loại")
        redo = await asyncio.gather(
            *(
                _regenerate(
                    llm, brief, reasons, idea=idea, feedback=feedback,
                    previous=[*previous, *variants], research=research, profile=profile,
                    siblings=list(briefs),
                )
                for brief, reasons in rejected
            )
        )  # fmt: skip
        for (brief, reasons), (variant, item_failures, item_adjustments) in zip(rejected, redo, strict=True):
            adjustments += item_adjustments
            if variant is not None:
                variants.append(variant)
                adjustments.append(f"{brief.label}: viết lại lần 2 thành công.")
            else:
                failures += [*reasons, *item_failures]
    else:
        for _, reasons in rejected:
            failures += reasons
    return PlanOutput(variants=variants, failures=failures, adjustments=adjustments)
