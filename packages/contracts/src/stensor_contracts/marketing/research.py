"""Research (Agent 00) models, ported from ``the old TypeScript code (tag legacy-nextjs-monolith)``."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from ..base import CamelModel, bounded

ResearchPolicy = Literal["auto", "always", "off"]
Confidence = Literal["high", "medium", "low"]
ResearchStatus = Literal["pending", "running", "done", "skipped", "failed"]


class ResearchQuery(CamelModel):
    q: bounded(180, 3)
    lang: Literal["vi", "en"] = "vi"
    topic: Literal["general", "news"] = "general"
    time_range: Literal["day", "week", "month", "year", "any"] = "any"
    purpose: bounded(160) | None = None


class _DecisionFields(CamelModel):
    reason: bounded(400, 3)
    confidence: Confidence = "medium"
    queries: list[ResearchQuery] = Field(default_factory=list, max_length=4)
    must_verify: list[bounded(180)] = Field(default_factory=list, max_length=4)


class ResearchDecisionWire(_DecisionFields):
    """Models sometimes omit ``needsSearch``; accept that and infer it."""

    needs_search: bool | None = None

    def normalize(self) -> ResearchDecision:
        needs = self.needs_search if self.needs_search is not None else bool(self.queries)
        return ResearchDecision(**{**self.model_dump(), "needs_search": needs})


class ResearchDecision(_DecisionFields):
    needs_search: bool

    @model_validator(mode="after")
    def _queries_required(self) -> ResearchDecision:
        if self.needs_search and not self.queries:
            raise ValueError("needsSearch=true phải có ít nhất 1 query.")
        return self


class ResearchFact(CamelModel):
    claim: bounded(260, 8)
    detail: bounded(500) | None = None
    source_ids: list[bounded(20)] = Field(min_length=1, max_length=5)
    confidence: Confidence = "medium"


class ResearchNumber(CamelModel):
    value: bounded(40, 1)
    unit: bounded(40) | None = None
    context: bounded(200)
    as_of: bounded(24) | None = None
    confidence: Confidence = "medium"
    source_ids: list[bounded(20)] = Field(min_length=1, max_length=5)


class ResearchEvent(CamelModel):
    date: bounded(24)
    event: bounded(220)
    source_ids: list[bounded(20)] = Field(min_length=1, max_length=5)


class ResearchBrief(CamelModel):
    summary: bounded(900, 10)
    facts: list[ResearchFact] = Field(default_factory=list, max_length=10)
    numbers: list[ResearchNumber] = Field(default_factory=list, max_length=8)
    timeline: list[ResearchEvent] = Field(default_factory=list, max_length=6)
    caveats: list[bounded(240)] = Field(default_factory=list, max_length=5)


class ResearchSource(CamelModel):
    id: bounded(20, 1)
    title: bounded(200)
    url: bounded(600)
    publisher: bounded(80, 1)
    published_at: bounded(40) | None = None
    score: float = Field(default=0, ge=0, le=1)


class ResearchBundle(ResearchBrief):
    version: Literal[1] = 1
    decision: ResearchDecision
    provider: bounded(40, 1)
    queries: list[bounded(160)] = Field(max_length=6)
    created_at: bounded(40, 1)
    sources: list[ResearchSource] = Field(max_length=12)
    credits: float | None = Field(default=None, ge=0)
    cached: bool | None = None


class ResearchRecord(CamelModel):
    version: Literal[1] = 1
    decision: ResearchDecision
    bundle: ResearchBundle | None = None
    created_at: bounded(40, 1)


class ResearchMeta(CamelModel):
    """Per-project research status shown in the UI."""

    policy: ResearchPolicy
    status: ResearchStatus
    needs_search: bool | None = None
    reason: str | None = None
    source_count: int | None = None
    credits: float | None = None
    cached: bool | None = None
    attempt_id: str | None = None
    at: str | None = None
    error: str | None = None
