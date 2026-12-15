"""Ground the narration in the research: cited facts must exist, and no number may be invented.

Runs after the budget is settled. Numbers that appear in the research but in a chapter that did not cite
it get the citation added by code. A number found nowhere is removed: first by asking the model to
rewrite that chapter without it (given only the facts it cites), then, if that fails, by dropping the
sentence that holds it. Without research there is nothing to compare with, so the numbers only get a
note for the editor.
"""

from __future__ import annotations

import re

from stensor_agent_kit import LLMClient
from stensor_contracts.marketing.format import FormatProfile
from stensor_contracts.marketing.research import ResearchBundle
from stensor_contracts.marketing.video import ChapterOutline, PlanVariant

from ..limits import PlanLimits
from ..research.refs import Ref, build_refs
from ..text import clean_ws, count_words
from .numbers import ALWAYS_OK, allowed_numbers, numbers_in, refs_containing, unsupported
from .repair import rewrite_chapter

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _facts_block(chapter: ChapterOutline, refs: list[Ref]) -> str:
    by_id = {r.id: r for r in refs}
    return "\n".join(f"- {by_id[f].id}: {by_id[f].text}" for f in chapter.facts if f in by_id)


def _drop_sentence_with(chapter: ChapterOutline, numbers: list[str], minimum: int) -> str | None:
    """Narration without the sentences that hold ``numbers``, if what is left is still long enough."""
    kept = [s for s in _SENTENCE_END.split(clean_ws(chapter.narration)) if not set(numbers_in(s)) & set(numbers)]
    text = " ".join(kept)
    return text if kept and count_words(text) >= minimum else None


def _cite_missing(variant: PlanVariant, refs: list[Ref], idea_numbers: set[str]) -> tuple[PlanVariant, int]:
    """Add the citation for a figure that is in the research but not cited by its chapter."""
    added, outline = 0, []
    for chapter in variant.outline:
        facts = list(chapter.facts)
        for number in numbers_in(chapter.narration):
            if number in ALWAYS_OK or number in idea_numbers:
                continue
            holders = refs_containing(number, refs)
            if holders and not any(h.id in facts for h in holders) and len(facts) < 4:
                facts.append(holders[0].id)
                added += 1
        outline.append(chapter.model_copy(update={"facts": facts}) if facts != chapter.facts else chapter)
    return variant.model_copy(update={"outline": outline}), added


async def ground_variant(
    llm: LLMClient | None,
    variant: PlanVariant,
    profile: FormatProfile,
    research: ResearchBundle | None,
    idea: str,
    *,
    label: str,
    tag: str,
) -> tuple[PlanVariant | None, list[str], list[str]]:
    """Returns (variant | None, failures, adjustments); None only when a number cannot be removed."""
    refs = build_refs(research)
    allowed = allowed_numbers(refs, idea)
    adjustments: list[str] = []
    if not research or not refs:
        loose = sorted({n for c in variant.outline for n in unsupported(c.narration, allowed)})
        if loose:
            adjustments.append(f"{label}: có số liệu chưa có nguồn ({', '.join(loose[:6])}), nên kiểm tra lại.")
        return variant, [], adjustments

    limits = PlanLimits.from_profile(profile)
    current, added = _cite_missing(variant, refs, set(numbers_in(idea)))
    if added:
        adjustments.append(f"{label}: tự gắn {added} mã dữ kiện cho chương có số liệu.")

    last = len(current.outline) - 1
    for i in range(len(current.outline)):
        bad = unsupported(current.outline[i].narration, allowed)
        if not bad:
            continue
        chapter = current.outline[i]
        minimum = limits.last_chapter_words_min if i == last else limits.narration_words_min
        narration: str | None = None
        if llm is not None:
            hint = f"Số {', '.join(bad)} KHÔNG có trong dữ liệu. Hãy bỏ số đó hoặc diễn đạt định tính."

            original = set(numbers_in(chapter.narration))

            def check(text: str, _bad: list[str] = bad, _original: set[str] = original) -> str | None:
                still = [n for n in unsupported(text, allowed) if n in _bad or n not in _original]
                return f"Vẫn còn số không có trong dữ liệu: {', '.join(still)}. Bỏ hẳn số đó." if still else None

            try:
                narration = await rewrite_chapter(
                    llm, chapter=chapter, index=i, total=len(current.outline), label=tag,
                    profile=profile, facts=_facts_block(chapter, refs) or hint, check=check,
                )  # fmt: skip
            except Exception:  # noqa: BLE001
                narration = None
        if narration is None:
            narration = _drop_sentence_with(chapter, bad, minimum)
            if narration is not None:
                adjustments.append(f"{label}: bỏ câu có số không có nguồn ở chương {i + 1} ({', '.join(bad)}).")
        else:
            adjustments.append(f"{label}: viết lại chương {i + 1} để bỏ số không có nguồn ({', '.join(bad)}).")
        if narration is None:
            return None, [f"{label}: chương {i + 1} có số {', '.join(bad)} không có trong dữ liệu và không bỏ được."], adjustments
        outline = list(current.outline)
        outline[i] = chapter.model_copy(update={"narration": narration})
        current = current.model_copy(update={"outline": outline})
    return current, [], adjustments
