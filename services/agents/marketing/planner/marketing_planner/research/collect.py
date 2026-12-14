"""Agent 00: decide whether the idea needs fresh web data, search, then summarise the hits.

The runtime executes the model's decision; the model gets no tools, so any JSON-mode model works.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from stensor_agent_kit import LLMClient
from stensor_contracts.marketing import ResearchOutput
from stensor_contracts.marketing.research import (
    ResearchBrief,
    ResearchBundle,
    ResearchDecision,
    ResearchDecisionWire,
    ResearchFact,
    ResearchMeta,
    ResearchPolicy,
    ResearchQuery,
    ResearchRecord,
    ResearchSource,
)

from ..settings import PlannerSettings
from . import prompt
from .cache import ResearchCache
from .search import SearchHit, SearchProvider, SearchQuery, is_quota_error
from .sources import host_of, publisher_from_url
from .usage import UsageStore, day_usage

log = logging.getLogger("planner.research")

DEFAULT_EXCLUDED_DOMAINS = (
    "facebook.com", "x.com", "twitter.com", "tiktok.com", "instagram.com", "pinterest.com",
    "quora.com", "reddit.com", "linkedin.com", "youtube.com",
)  # fmt: skip
MAX_SOURCES = 10


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _truncate(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _self_query(idea: str) -> ResearchQuery:
    return ResearchQuery(q=idea[:180], lang="vi", topic="general", time_range="any")


def skip_decision(reason: str) -> ResearchDecision:
    return ResearchDecision(needs_search=False, reason=reason, confidence="high")


def meta_for(
    policy: ResearchPolicy, decision: ResearchDecision, status: str, **extra
) -> ResearchMeta:
    reason = extra.pop("reason", None) or decision.reason
    return ResearchMeta(
        policy=policy,
        status=status,
        needs_search=decision.needs_search,
        reason=reason,
        at=_now(),
        **extra,
    )


def enforce_policy(
    decision: ResearchDecision, idea: str, policy: ResearchPolicy, max_queries: int
) -> ResearchDecision:
    seen: set[str] = set()
    queries: list[ResearchQuery] = []
    for q in decision.queries:
        key = q.q.strip().lower()
        if len(key) >= 3 and key not in seen:
            seen.add(key)
            queries.append(q)
    queries = queries[:max_queries]

    if policy == "always" and not decision.needs_search:
        return decision.model_copy(
            update={
                "needs_search": True,
                "reason": decision.reason or "Dự án yêu cầu luôn tìm thông tin mới.",
                "queries": queries or [_self_query(idea)],
            }
        )
    if not decision.needs_search:
        # An unsure editor should verify once instead of writing from possibly stale knowledge.
        if policy == "auto" and decision.confidence != "high":
            return decision.model_copy(update={"needs_search": True, "queries": [_self_query(idea)]})
        return decision.model_copy(update={"needs_search": False, "queries": []})
    return decision.model_copy(update={"needs_search": True, "queries": queries or [_self_query(idea)]})


def normalize_url_key(raw_url: str) -> str:
    """URL key used only for deduplication, never shown to users."""
    try:
        url = urlparse(raw_url)
        host = (url.hostname or "").lower().removeprefix("www.")
        params = [
            (k, v)
            for k, v in parse_qsl(url.query, keep_blank_values=True)
            if not (k.lower().startswith("utm_") or k in ("ref", "source"))
        ]
        path = url.path.rstrip("/") or "/"
        return urlunparse((url.scheme, host, path, "", urlencode(params), ""))
    except ValueError:
        return raw_url.strip()


def _is_excluded(raw_url: str, domains: list[str]) -> bool:
    host = host_of(raw_url)
    if not host:
        return True
    return any(host == d or host.endswith(f".{d}") for d in domains)


def dedupe_hits(
    hits: list[SearchHit], extra_excluded: str = "", max_sources: int = MAX_SOURCES
) -> list[SearchHit]:
    extra = [d.strip().lower() for d in extra_excluded.split(",") if d.strip()]
    domains = [*DEFAULT_EXCLUDED_DOMAINS, *extra]
    by_url: dict[str, SearchHit] = {}
    for hit in hits:
        if not hit.url.startswith("http") or not hit.content.strip():
            continue
        if _is_excluded(hit.url, domains):
            continue
        key = normalize_url_key(hit.url)
        current = by_url.get(key)
        if current is None or hit.score > current.score:
            by_url[key] = hit
    ordered = sorted(by_url.values(), key=lambda h: (h.published_at or ""), reverse=True)
    ordered.sort(key=lambda h: h.score, reverse=True)  # stable: score first, then newest
    return ordered[:max_sources]


def to_research_sources(hits: list[prompt.BriefHit]) -> list[ResearchSource]:
    out = []
    for hit in hits:
        publisher = publisher_from_url(hit.url)
        out.append(
            ResearchSource(
                id=hit.id,
                title=_truncate(hit.title or publisher, 200),
                url=hit.url[:600],
                publisher=publisher[:80],
                published_at=hit.published_at,
                score=max(0.0, min(1.0, hit.score)),
            )
        )
    return out


def fallback_brief(hits: list[prompt.BriefHit]) -> ResearchBrief:
    facts = []
    for h in hits[:5]:
        claim = next((t for t in (h.title, h.content) if len(t.strip()) >= 8), None)
        if claim is None:
            continue
        facts.append(
            ResearchFact(
                claim=_truncate(claim, 220),
                detail=_truncate(h.content, 300),
                source_ids=[h.id],
                confidence="medium",
            )
        )
    summary = " · ".join(h.title for h in hits[:3] if h.title)[:900]
    return ResearchBrief(
        summary=summary if len(summary) >= 10 else "Chưa tóm tắt được nguồn; chỉ có tiêu đề và trích đoạn.",
        facts=facts,
        caveats=["Thông tin được tóm tắt tự động; nên kiểm tra lại trước khi dùng số liệu."],
    )


def sanitize_brief(brief: ResearchBrief, hits: list[prompt.BriefHit]) -> ResearchBrief:
    allowed = {h.id for h in hits}

    def ids(values: list[str]) -> list[str]:
        return [v for v in values if v in allowed][:3]

    def keep(items, limit):
        out = []
        for item in items:
            sids = ids(item.source_ids)
            if sids:
                out.append(item.model_copy(update={"source_ids": sids}))
        return out[:limit]

    return brief.model_copy(
        update={
            "facts": keep(brief.facts, 8),
            "numbers": keep(brief.numbers, 6),
            "timeline": keep(brief.timeline, 5),
            "caveats": brief.caveats[:4],
        }
    )


class Researcher:
    def __init__(
        self,
        settings: PlannerSettings,
        llm: LLMClient | None,
        provider: SearchProvider | None,
        cache: ResearchCache,
        usage: UsageStore,
    ) -> None:
        self.settings, self.llm, self.provider = settings, llm, provider
        self.cache, self.usage = cache, usage

    async def decide(
        self, idea: str, feedback: str, policy: ResearchPolicy, *, force: bool = False
    ) -> ResearchDecision:
        s = self.settings
        if policy == "off":
            return skip_decision("Dự án đang tắt tìm thông tin web.")
        if s.mock_agents:
            return skip_decision("Chế độ thử nghiệm, không gọi tìm kiếm web.")
        if not s.search_configured or self.provider is None:
            return skip_decision("Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có.")

        key = self.cache.decision_key(policy, idea, feedback)
        if not force and (cached := self.cache.read_decision(key)):
            return enforce_policy(cached, idea, policy, s.max_queries)
        try:
            assert self.llm is not None
            wire = await self.llm.complete_json(
                label="agent00-research",
                system=prompt.build_research_system(policy, prompt.today_label(s.tz)),
                user=prompt.build_research_user(idea, feedback),
                schema=ResearchDecisionWire,
                temperature=0.2,
            )
            enforced = enforce_policy(wire.normalize(), idea, policy, s.max_queries)
            try:
                self.cache.write_decision(key, enforced)
            except OSError:
                log.debug("không ghi được cache quyết định", exc_info=True)
            return enforced
        except Exception as exc:  # noqa: BLE001 - research must never block planning
            log.warning("không quyết định được nhu cầu tìm kiếm: %s", exc)
            if policy == "always":
                return ResearchDecision(
                    needs_search=True,
                    reason="Không kiểm tra được nhu cầu; tìm một truy vấn cơ bản trước khi viết.",
                    confidence="low",
                    queries=[_self_query(idea)],
                )
            return skip_decision("Không kiểm tra được nhu cầu tìm kiếm; viết từ kiến thức sẵn có.")

    async def collect(
        self, idea: str, feedback: str, policy: ResearchPolicy, *, force: bool = False
    ) -> ResearchOutput:
        s = self.settings
        decision = await self.decide(idea, feedback, policy, force=force)
        record = ResearchRecord(decision=decision, created_at=_now())

        def done(meta: ResearchMeta, rec: ResearchRecord | None = record) -> ResearchOutput:
            return ResearchOutput(meta=meta, record=rec)

        if not decision.needs_search:
            return done(meta_for(policy, decision, "skipped"))
        if self.provider is None:
            return done(
                meta_for(
                    policy, decision, "failed",
                    reason="Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có.",
                )
            )  # fmt: skip

        key = ResearchCache.bundle_key(decision, self.provider.id)
        if not force and (cached := self.cache.read_bundle(key)):
            meta = meta_for(
                policy, decision, "done", source_count=len(cached.sources), credits=0, cached=True
            )
            return done(meta, record.model_copy(update={"bundle": cached}))

        ledger = self.usage.read()
        limit = s.research_daily_credit_limit
        limit_value = float("inf") if limit <= 0 else float(limit)
        estimate = s.estimated_credits
        queries = decision.queries[: s.max_queries]
        allowed: list[ResearchQuery] = []
        simulated = day_usage(ledger, s.tz).credits
        for q in queries:
            if ledger.quota_exhausted_at or (
                limit_value != float("inf") and simulated + estimate > limit_value
            ):
                break
            allowed.append(q)
            simulated += estimate
        if not allowed:
            return done(
                meta_for(
                    policy, decision, "skipped",
                    reason="Đã chạm hạn mức tìm kiếm hôm nay; viết từ kiến thức sẵn có.",
                )
            )  # fmt: skip

        settled = await asyncio.gather(
            *(
                self.provider.search(SearchQuery(q.q, q.lang, q.topic, q.time_range))
                for q in allowed
            ),
            return_exceptions=True,
        )
        hits: list[SearchHit] = []
        credits, searches, quota_hit, errors = 0.0, 0, False, []
        for q, result in zip(allowed, settled, strict=True):
            if isinstance(result, BaseException):
                quota_hit = quota_hit or is_quota_error(result)
                errors.append(f"{q.q}: {result}")
                continue
            hits.extend(result.hits)
            credits += result.credits if result.credits is not None else estimate
            searches += 1
        if credits > 0 or searches > 0:
            await self.usage.record(credits=credits, searches=searches, projects=1)
        if quota_hit:
            await self.usage.mark_quota_exhausted()

        deduped = dedupe_hits(hits, s.research_exclude_domains)
        if not deduped:
            reason = (
                "Tavily đã hết hạn mức; viết từ kiến thức sẵn có."
                if quota_hit
                else "Không tìm thấy kết quả phù hợp; viết từ kiến thức sẵn có."
            )
            return done(
                meta_for(
                    policy, decision, "failed", reason=reason, credits=credits,
                    error=_truncate(" | ".join(errors), 500) if errors else None,
                )
            )  # fmt: skip

        brief_hits = [
            prompt.BriefHit(
                id=f"s{i}", title=h.title, url=h.url, publisher=publisher_from_url(h.url),
                content=h.content, score=h.score, published_at=h.published_at,
            )
            for i, h in enumerate(deduped, 1)
        ]  # fmt: skip
        try:
            assert self.llm is not None
            generated = await self.llm.complete_json(
                label="agent00-brief",
                system=prompt.build_brief_system(),
                user=prompt.build_brief_user(decision, brief_hits),
                schema=ResearchBrief,
                temperature=0.2,
            )
            brief = sanitize_brief(generated, brief_hits)
            if not brief.summary and not brief.facts and not brief.numbers:
                brief = fallback_brief(brief_hits)
        except Exception as exc:  # noqa: BLE001
            log.warning("tóm tắt lỗi, dùng brief dự phòng: %s", exc)
            brief = fallback_brief(brief_hits)

        bundle = ResearchBundle(
            **brief.model_dump(),
            decision=decision,
            provider=self.provider.id,
            queries=[q.q[:160] for q in decision.queries],
            created_at=_now(),
            sources=to_research_sources(brief_hits),
            credits=credits,
            cached=False,
        )
        if len(allowed) == len(queries) and not errors:
            try:
                self.cache.write_bundle(key, bundle)
            except OSError:
                log.warning("không ghi được cache research", exc_info=True)

        log.info("%d truy vấn · %s credit · %d nguồn", len(allowed), credits, len(bundle.sources))
        meta = meta_for(policy, decision, "done", source_count=len(bundle.sources), credits=credits)
        return done(meta, record.model_copy(update={"bundle": bundle}))
