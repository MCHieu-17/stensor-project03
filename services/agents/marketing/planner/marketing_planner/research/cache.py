"""Research and decision caches (JSON files under ``storage/cache/research``)."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from stensor_contracts.marketing.research import ResearchBundle, ResearchDecision

from ..settings import PlannerSettings
from .usage import usage_date_key


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _fresh(cached_at: str, max_age_hours: float) -> bool:
    if max_age_hours <= 0:
        return False
    try:
        at = datetime.fromisoformat(cached_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    return (datetime.now(UTC) - at).total_seconds() <= max_age_hours * 3600


def _write_atomic(file: Path, payload: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")
    os.replace(tmp, file)


def _read(file: Path) -> dict | None:
    try:
        return json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return None


class ResearchCache:
    def __init__(self, root: Path, settings: PlannerSettings) -> None:
        self.root, self.settings = root, settings

    # ---- bundles ---------------------------------------------------------------------------

    @staticmethod
    def bundle_key(decision: ResearchDecision, provider: str) -> str:
        queries = sorted(
            (
                {"q": q.q.strip().lower(), "lang": q.lang, "topic": q.topic, "timeRange": q.time_range}
                for q in decision.queries
            ),
            key=lambda item: item["q"],
        )
        must = sorted(m.lower() for m in decision.must_verify)
        return sha256(
            json.dumps({"provider": provider, "queries": queries, "mustVerify": must}, sort_keys=True)
        )

    def ttl_hours(self, bundle: ResearchBundle) -> float:
        """News/current topics get a shorter cache so a follow-up run can see updates."""
        news = any(
            q.topic == "news" or q.time_range in ("day", "week") for q in bundle.decision.queries
        )
        return (
            self.settings.research_news_cache_ttl_hours
            if news
            else self.settings.research_cache_ttl_hours
        )

    def read_bundle(self, key: str) -> ResearchBundle | None:
        raw = _read(self.root / f"{key}.json")
        if not raw:
            return None
        try:
            bundle = ResearchBundle.model_validate(raw["bundle"])
            if not _fresh(raw["cachedAt"], self.ttl_hours(bundle)):
                return None
        except (KeyError, ValueError):
            return None
        return bundle.model_copy(update={"cached": True})

    def write_bundle(self, key: str, bundle: ResearchBundle) -> None:
        _write_atomic(
            self.root / f"{key}.json",
            {
                "version": 1,
                "key": key,
                "bundle": bundle.model_copy(update={"cached": False}).wire(),
                "cachedAt": datetime.now(UTC).isoformat(),
            },
        )

    # ---- decisions -------------------------------------------------------------------------

    def decision_key(self, policy: str, idea: str, feedback: str) -> str:
        return sha256(
            json.dumps(
                {
                    "version": 2,
                    "policy": policy,
                    "idea": idea.strip().lower(),
                    "feedback": feedback.strip().lower(),
                    "day": usage_date_key(self.settings.tz),
                },
                sort_keys=True,
            )
        )

    def read_decision(self, key: str) -> ResearchDecision | None:
        raw = _read(self.root / "decisions" / f"{key}.json")
        if not raw:
            return None
        try:
            if not _fresh(raw["cachedAt"], 24):
                return None
            return ResearchDecision.model_validate(raw["decision"])
        except (KeyError, ValueError):
            return None

    def write_decision(self, key: str, decision: ResearchDecision) -> None:
        _write_atomic(
            self.root / "decisions" / f"{key}.json",
            {
                "version": 1,
                "key": key,
                "decision": decision.wire(),
                "cachedAt": datetime.now(UTC).isoformat(),
            },
        )
