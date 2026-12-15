"""Stable ids for the research data (F1… facts, N1… numbers, T1… timeline events).

The planner cites these ids per chapter instead of writing a free-text source. From the ids the code
derives the credit shown on screen and checks every figure in the narration against the data.
"""

from __future__ import annotations

from dataclasses import dataclass

from stensor_contracts.marketing.research import ResearchBundle


@dataclass(frozen=True)
class Ref:
    id: str
    kind: str  # fact | number | timeline
    text: str  # everything a figure could be taken from
    source_ids: tuple[str, ...]
    confidence: str = "medium"


def build_refs(research: ResearchBundle | None) -> list[Ref]:
    if research is None:
        return []
    refs: list[Ref] = []
    for i, f in enumerate(research.facts, 1):
        refs.append(Ref(f"F{i}", "fact", f"{f.claim} {f.detail or ''}".strip(), tuple(f.source_ids), f.confidence))
    for i, n in enumerate(research.numbers, 1):
        text = " ".join(p for p in (n.value, n.unit or "", n.context, n.as_of or "") if p)
        refs.append(Ref(f"N{i}", "number", text, tuple(n.source_ids), n.confidence))
    for i, t in enumerate(research.timeline, 1):
        refs.append(Ref(f"T{i}", "timeline", f"{t.date} {t.event}", tuple(t.source_ids), "medium"))
    return refs


def refs_by_id(research: ResearchBundle | None) -> dict[str, Ref]:
    return {r.id: r for r in build_refs(research)}


def publisher_of(ref_ids: list[str], research: ResearchBundle | None) -> str | None:
    """The publisher of the first cited ref that has a known source."""
    if research is None:
        return None
    by_id, sources = refs_by_id(research), {s.id: s for s in research.sources}
    for ref_id in ref_ids:
        ref = by_id.get(ref_id)
        for source_id in ref.source_ids if ref else ():
            if source_id in sources:
                return sources[source_id].publisher
    return None
