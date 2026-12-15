"""Publisher names and the source-credit policy (a credit on screen must be verifiable)."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlparse

from stensor_contracts.marketing.research import ResearchBundle, ResearchSource
from stensor_contracts.marketing.video import PlanVariant

from .refs import publisher_of, refs_by_id

PUBLISHER_NAMES = {
    "theverge.com": "The Verge", "nvidia.com": "NVIDIA", "openai.com": "OpenAI",
    "anthropic.com": "Anthropic", "deepmind.google": "Google DeepMind",
    "deepmind.com": "Google DeepMind", "blog.google": "Google", "googleblog.com": "Google",
    "microsoft.com": "Microsoft", "github.com": "GitHub", "arxiv.org": "arXiv",
    "techcrunch.com": "TechCrunch", "wired.com": "WIRED", "reuters.com": "Reuters",
    "bloomberg.com": "Bloomberg", "nytimes.com": "The New York Times", "bbc.com": "BBC",
    "cnbc.com": "CNBC", "engadget.com": "Engadget", "arstechnica.com": "Ars Technica",
    "mit.edu": "MIT", "stanford.edu": "Stanford", "wikipedia.org": "Wikipedia",
    "genk.vn": "GenK", "vnexpress.net": "VnExpress", "tinhte.vn": "Tinh tế",
    "vietnamnet.vn": "VietNamNet", "ictnews.vn": "ICTNews", "baodautu.vn": "Báo Đầu tư",
    "tuoitre.vn": "Tuổi Trẻ", "thanhnien.vn": "Thanh Niên",
}  # fmt: skip
_SORTED_DOMAINS = sorted(PUBLISHER_NAMES, key=len, reverse=True)


def normalize_name(value: str) -> str:
    value = value.lower().replace("đ", "d")
    value = "".join(c for c in unicodedata.normalize("NFD", value) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def is_http_url(value: str) -> bool:
    try:
        return urlparse(value).scheme in ("http", "https")
    except ValueError:
        return False


def host_of(raw_url: str) -> str:
    try:
        host = (urlparse(raw_url).hostname or "").lower()
    except ValueError:
        return ""
    return host.removeprefix("www.")


def publisher_from_url(raw_url: str) -> str:
    """Human-readable publisher derived from the URL, never from model output."""
    host = host_of(raw_url)
    if not host:
        return "Nguồn"
    for domain in _SORTED_DOMAINS:
        if host == domain or host.endswith(f".{domain}"):
            return PUBLISHER_NAMES[domain]
    return host


def match_source(credit: str, sources: list[ResearchSource]) -> str | None:
    raw = credit.strip()
    if not raw or not sources:
        return None
    normalized = normalize_name(raw)
    if not normalized:
        return None
    credit_host = host_of(raw) if is_http_url(raw) else ""

    for source in sources:
        publisher = normalize_name(source.publisher)
        host = normalize_name(host_of(source.url))
        title = normalize_name(source.title)
        if normalized == publisher and len(publisher) >= 2:
            return source.publisher
        if len(publisher) >= 4 and publisher in normalized:
            return source.publisher
        if len(normalized) >= 4 and normalized in publisher:
            return source.publisher
        if credit_host and credit_host == host_of(source.url):
            return source.publisher
        if len(host) >= 5 and host in normalized:
            return source.publisher
        if len(host) >= 5 and len(normalized) >= 5 and normalized in host:
            return source.publisher
        # Models sometimes name the publication instead of the domain ("AI Socratic").
        if len(normalized) >= 8 and normalized in title:
            return source.publisher
    return None


def unique_publishers(sources: list[ResearchSource]) -> list[str]:
    return [p for p in dict.fromkeys(s.publisher for s in sources) if p]


def apply_source_policy(variant: PlanVariant, research: ResearchBundle | None) -> tuple[PlanVariant, int]:
    """The credit comes from the facts a chapter cites; a free-text credit must match a fetched source.

    Unknown fact ids are dropped. Without research there are no credits at all. ``variant.sources`` lists
    the publishers behind the whole plan (the video-wide credit shown in chapters without a credit of their own).
    """
    sources = research.sources if research else []
    known = refs_by_id(research)
    dropped = 0
    outline = []
    for chapter in variant.outline:
        facts = [f for f in dict.fromkeys(chapter.facts) if f in known]
        if facts != chapter.facts:
            chapter = chapter.model_copy(update={"facts": facts})
        derived = publisher_of(facts, research)
        credit = derived or (chapter.source or "").strip()
        if not credit:
            outline.append(chapter)
            continue
        canonical = derived or match_source(credit, sources)
        if not canonical:
            dropped += 1
            outline.append(chapter.model_copy(update={"source": None}))
            continue
        outline.append(chapter.model_copy(update={"source": canonical[:64]}))
    publishers = list(dict.fromkeys(c.source for c in outline if c.source))
    return variant.model_copy(update={"outline": outline, "sources": publishers[:8]}), dropped
