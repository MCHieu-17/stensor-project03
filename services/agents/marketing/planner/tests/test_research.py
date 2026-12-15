import httpx
import pytest
from marketing_planner.research.collect import (
    dedupe_hits,
    enforce_policy,
    fallback_brief,
    normalize_url_key,
    to_research_sources,
)
from marketing_planner.research.prompt import BriefHit
from marketing_planner.research.search import (
    SearchError,
    SearchHit,
    SearchQuery,
    TavilyProvider,
    is_quota_error,
)
from marketing_planner.research.sources import apply_source_policy, match_source, publisher_from_url
from marketing_planner.research.usage import (
    UsageDay,
    UsageLedger,
    can_spend,
    usage_date_key,
    usage_month_key,
)
from pydantic import ValidationError
from stensor_contracts.marketing.research import ResearchBundle, ResearchDecision, ResearchQuery

from .conftest import valid_variant, with_chapter

TZ = "Asia/Ho_Chi_Minh"


def hit(**kw) -> SearchHit:
    base = dict(
        title="The Verge article",
        url="https://www.theverge.com/a?utm_source=x",
        content="A concrete fact from the source.",
        score=0.8,
        published_at="2026-12-01",
    )
    return SearchHit(**{**base, **kw})


def bundle() -> ResearchBundle:
    return ResearchBundle.model_validate(
        {
            "decision": {
                "needsSearch": True, "reason": "Có số liệu mới.", "confidence": "high",
                "queries": [{"q": "test"}], "mustVerify": [],
            },
            "provider": "tavily", "queries": ["test"], "createdAt": "2026-12-14T00:00:00.000Z",
            "summary": "Tóm tắt dài đủ mười ký tự", "facts": [], "numbers": [], "timeline": [],
            "caveats": [],
            "sources": [
                {"id": "s1", "title": "World model", "url": "https://www.theverge.com/world-model",
                 "publisher": "The Verge", "score": 0.8},
                {"id": "s2", "title": "NVIDIA news", "url": "https://nvidia.com/news",
                 "publisher": "NVIDIA", "score": 0.7},
            ],
        }
    )  # fmt: skip


# ------------------------------------------------------------------ collect


def test_normalize_url_key_strips_www_tracking_and_slash():
    assert (
        normalize_url_key("https://www.TheVerge.com/a/b/?utm_source=x&ref=y#z")
        == "https://theverge.com/a/b"
    )


def test_dedupe_keeps_best_score_and_drops_social():
    results = dedupe_hits(
        [
            hit(score=0.4),
            hit(score=0.9),
            hit(url="https://facebook.com/post", score=1),
            hit(url="https://example.com/b", content="Another fact", score=0.3),
        ]
    )
    assert len(results) == 2 and results[0].score == 0.9
    assert all("facebook" not in r.url for r in results)


def test_fallback_brief_is_usable():
    hits = [
        BriefHit(id="s1", title="Article A", url="https://theverge.com/a", publisher="The Verge",
                 content="fact a", score=0.8),
        BriefHit(id="s2", title="Second article", url="https://example.com/b", publisher="example.com",
                 content="fact b", score=0.5),
    ]  # fmt: skip
    brief = fallback_brief(hits)
    assert len(brief.facts) == 2 and brief.facts[0].source_ids[0] == "s1" and brief.caveats


def test_sources_map_publisher_deterministically():
    src = to_research_sources(
        [BriefHit(id="s1", title="Article", url="https://www.theverge.com/a", publisher="x",
                  content="c", score=0.8, published_at="2026-12-01")]
    )  # fmt: skip
    assert src[0].publisher == "The Verge" and src[0].id == "s1"


def test_decision_needs_a_query_when_searching():
    with pytest.raises(ValidationError):
        ResearchDecision(needs_search=True, reason="Cần dữ liệu mới.", confidence="high")
    ResearchDecision(needs_search=False, reason="Khái niệm ổn định.", confidence="high")


def test_policy_always_forces_a_query_and_auto_verifies_when_unsure():
    stable = ResearchDecision(needs_search=False, reason="Ổn định.", confidence="high")
    forced = enforce_policy(stable, "world model", "always", 3)
    assert forced.needs_search and forced.queries[0].q == "world model"

    unsure = ResearchDecision(needs_search=False, reason="Không chắc.", confidence="low")
    assert enforce_policy(unsure, "x tên lạ", "auto", 3).needs_search
    assert not enforce_policy(stable, "x", "auto", 3).needs_search

    many = ResearchDecision(
        needs_search=True, reason="Cần.", confidence="high",
        queries=[ResearchQuery(q="Một", lang="vi"), ResearchQuery(q="một", lang="vi"),
                 ResearchQuery(q="Hai truy vấn"), ResearchQuery(q="Ba truy vấn")],
    )  # fmt: skip
    assert len(enforce_policy(many, "i", "auto", 2).queries) == 2


# ------------------------------------------------------------------ sources


def test_publisher_derived_from_domain():
    assert publisher_from_url("https://www.theverge.com/a") == "The Verge"
    assert publisher_from_url("https://blog.nvidia.com/a") == "NVIDIA"
    assert publisher_from_url("https://unknown.example/a") == "unknown.example"


def test_credit_must_match_real_publisher_or_host():
    sources = bundle().sources
    assert match_source("The Verge (2026)", sources) == "The Verge"
    assert match_source("the verge", sources) == "The Verge"
    assert match_source("https://nvidia.com/news", sources) == "NVIDIA"
    assert match_source("Random Blog", sources) is None


def test_source_policy_drops_unknown_and_canonicalises_known():
    v = with_chapter(valid_variant(), 0, source="NVIDIA blog")
    ok, dropped = apply_source_policy(v, bundle())
    assert dropped == 1  # fixture chapter 5 carries "nguồn minh hoạ", which matches nothing
    assert ok.outline[0].source == "NVIDIA" and ok.outline[4].source is None


def test_source_policy_without_research_removes_every_credit():
    v = with_chapter(valid_variant(), 0, source="The Verge")
    out, dropped = apply_source_policy(v, None)
    assert dropped == 2 and all(c.source is None for c in out.outline)


def test_every_chapter_with_a_matching_source_keeps_it_and_the_plan_lists_its_publishers():
    v = valid_variant()
    for i in range(4):
        v = with_chapter(v, i, source="NVIDIA")
    v = with_chapter(v, 4, source=None)
    out, dropped = apply_source_policy(v, bundle())
    assert sum(1 for c in out.outline if c.source) == 4 and dropped == 0
    assert out.sources == ["NVIDIA"]


# ------------------------------------------------------------------ usage


def ledger(credits: float) -> UsageLedger:
    key = usage_date_key(TZ)
    return UsageLedger(month=usage_month_key(TZ), days={key: UsageDay(credits=credits, searches=3)})


def test_can_spend_respects_daily_limit():
    assert can_spend(ledger(9), 2, 25, TZ)
    assert not can_spend(ledger(24), 2, 25, TZ)
    assert can_spend(ledger(24), 1, 25, TZ)


def test_can_spend_blocks_after_quota_exhaustion():
    value = ledger(1)
    value.quota_exhausted_at = "2026-12-14T00:00:00Z"
    assert not can_spend(value, 1, 25, TZ)


def test_date_keys_format():
    assert len(usage_date_key(TZ)) == 10 and len(usage_month_key(TZ)) == 7


# ------------------------------------------------------------------ tavily


def provider(handler) -> TavilyProvider:
    return TavilyProvider(
        "tvly-test", client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )


async def test_tavily_maps_results_date_and_credits():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": "World model explained", "url": "https://www.theverge.com/world-model",
                     "content": "A world model predicts what happens next.", "score": 0.82,
                     "published_date": "Tue, 01 Dec 2026 10:00:00 GMT"},
                    {"title": "", "url": "https://example.com/empty", "content": "", "score": 0.1},
                ],
                "usage": {"credits": 1},
            },
        )  # fmt: skip

    res = await provider(handler).search(SearchQuery("world model", "vi", "general", "month"))
    assert res.credits == 1 and len(res.hits) == 1
    assert res.hits[0].published_at == "2026-12-01" and res.hits[0].provider == "tavily"
    assert captured["country"] == "vietnam" and captured["language"] == "vi"
    assert captured["time_range"] == "month"


async def test_tavily_quota_error_is_not_retryable():
    p = provider(lambda r: httpx.Response(432, json={"detail": {"error": "plan limit exceeded"}}))
    with pytest.raises(SearchError) as err:
        await p.search(SearchQuery("test", "en"))
    assert err.value.status == 432 and not err.value.retryable and "hạn mức" in str(err.value)
    assert is_quota_error(err.value)


async def test_tavily_401_names_the_key():
    p = provider(lambda r: httpx.Response(401, text="unauthorized"))
    with pytest.raises(SearchError, match="API key"):
        await p.search(SearchQuery("test", "en"))
