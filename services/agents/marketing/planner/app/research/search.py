"""Web search providers. Only Tavily for now; the interface keeps others pluggable."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol

import httpx

TAVILY_ENDPOINT = "https://api.tavily.com/search"


@dataclass(frozen=True)
class SearchQuery:
    q: str
    lang: Literal["vi", "en"] = "vi"
    topic: Literal["general", "news"] = "general"
    time_range: str = "any"


@dataclass
class SearchHit:
    title: str
    url: str
    content: str
    score: float
    published_at: str | None = None
    provider: str = "tavily"


@dataclass
class SearchResponse:
    hits: list[SearchHit] = field(default_factory=list)
    credits: float | None = None  # real usage when the provider reports it


class SearchError(Exception):
    def __init__(self, message: str, status: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.status, self.retryable = status, retryable


def is_quota_error(error: BaseException) -> bool:
    return isinstance(error, SearchError) and error.status in (432, 433)


class SearchProvider(Protocol):
    id: str

    async def search(self, query: SearchQuery) -> SearchResponse: ...


def _iso_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime

            return parsedate_to_datetime(value).date().isoformat()
        except (TypeError, ValueError):
            return None


def _error_message(body: str) -> str:
    try:
        detail = json.loads(body).get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, dict) and detail.get("error"):
            return str(detail["error"])
    except (ValueError, AttributeError):
        pass
    return body[:300] or "Tavily trả về lỗi."


class TavilyProvider:
    """One call returns ranked snippets that are already clean enough for an LLM."""

    id = "tavily"

    def __init__(
        self,
        api_key: str,
        *,
        depth: str = "basic",
        max_results: int = 6,
        timeout_sec: float = 15.0,
        endpoint: str = TAVILY_ENDPOINT,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key, self.depth, self.endpoint = api_key, depth, endpoint
        self.max_results = max(1, min(20, max_results))
        self._client = client or httpx.AsyncClient(timeout=timeout_sec)

    async def search(self, query: SearchQuery) -> SearchResponse:
        body: dict = {
            "query": query.q,
            "search_depth": self.depth,
            "topic": query.topic,
            "max_results": self.max_results,
            "chunks_per_source": 2,
            "include_answer": False,
            "include_raw_content": False,
            "include_published_date": True,
            "include_usage": True,
            "language": query.lang,
        }
        if query.topic == "general" and query.lang == "vi":
            body["country"] = "vietnam"
        if query.time_range != "any":
            body["time_range"] = query.time_range

        try:
            res = await self._client.post(
                self.endpoint, json=body, headers={"Authorization": f"Bearer {self.api_key}"}
            )
        except httpx.TimeoutException as exc:
            raise SearchError("Tavily phản hồi quá chậm.", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise SearchError(f"Không kết nối được Tavily: {exc}", retryable=True) from exc

        if res.status_code >= 400:
            status = res.status_code
            hint = (
                "Tavily API key không hợp lệ."
                if status == 401
                else "Tavily đã hết hạn mức tìm kiếm."
                if status in (432, 433)
                else f"Tavily trả về lỗi {status}: {_error_message(res.text)}"
            )
            raise SearchError(hint, status, retryable=status == 429 or status >= 500)

        try:
            data = res.json()
            results = data.get("results") or []
            credits = (data.get("usage") or {}).get("credits")
        except ValueError as exc:
            raise SearchError(f"Tavily trả về dữ liệu không hợp lệ: {exc}") from exc

        hits = [
            SearchHit(
                title=(item.get("title") or "").strip(),
                url=(item.get("url") or "").strip(),
                content=(item.get("content") or "").strip(),
                score=float(item.get("score") or 0),
                published_at=_iso_date(item.get("published_date")),
            )
            for item in results
            if isinstance(item, dict)
        ]
        return SearchResponse(
            [h for h in hits if h.url.startswith("http") and h.content],
            float(credits) if isinstance(credits, int | float) else None,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
