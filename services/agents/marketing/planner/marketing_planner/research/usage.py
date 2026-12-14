"""Daily Tavily credit ledger (JSON file on the shared storage volume)."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

log = logging.getLogger("planner.usage")


class UsageDay(BaseModel):
    credits: float = 0
    searches: int = 0
    projects: int = 0


class UsageLedger(BaseModel):
    version: int = 1
    month: str
    days: dict[str, UsageDay] = Field(default_factory=dict)
    quota_exhausted_at: str | None = None


def usage_date_key(tz: str, moment: datetime | None = None) -> str:
    """YYYY-MM-DD in the app timezone, so the daily budget resets at local midnight."""
    moment = moment or datetime.now(UTC)
    return moment.astimezone(ZoneInfo(tz)).strftime("%Y-%m-%d")


def usage_month_key(tz: str, moment: datetime | None = None) -> str:
    return usage_date_key(tz, moment)[:7]


def day_usage(ledger: UsageLedger, tz: str) -> UsageDay:
    return ledger.days.get(usage_date_key(tz), UsageDay())


def can_spend(ledger: UsageLedger, estimated: float, limit: float, tz: str) -> bool:
    """Pure check used before each query. ``limit`` of ``inf`` disables the cap."""
    if math.isinf(limit):
        return True
    if ledger.quota_exhausted_at:
        return False
    return day_usage(ledger, tz).credits + max(0, estimated) <= limit


class UsageStore:
    def __init__(self, file: Path, tz: str) -> None:
        self.file, self.tz = file, tz
        self._lock = asyncio.Lock()

    def _empty(self) -> UsageLedger:
        return UsageLedger(month=usage_month_key(self.tz))

    def read(self) -> UsageLedger:
        try:
            ledger = UsageLedger.model_validate(json.loads(self.file.read_text("utf-8")))
        except FileNotFoundError:
            return self._empty()
        except (ValueError, OSError) as exc:
            log.warning("không đọc được usage.json: %s", exc)
            return self._empty()
        return ledger if ledger.month == usage_month_key(self.tz) else self._empty()

    def _write(self, ledger: UsageLedger) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(ledger.model_dump_json(indent=2), "utf-8")
        os.replace(tmp, self.file)

    async def record(self, *, credits: float = 0, searches: int = 0, projects: int = 0) -> None:
        async with self._lock:
            ledger = self.read()
            key = usage_date_key(self.tz)
            cur = ledger.days.get(key, UsageDay())
            ledger.days[key] = UsageDay(
                credits=cur.credits + max(0, credits),
                searches=cur.searches + max(0, searches),
                projects=cur.projects + max(0, projects),
            )
            self._write(ledger)

    async def mark_quota_exhausted(self) -> None:
        async with self._lock:
            ledger = self.read()
            ledger.quota_exhausted_at = datetime.now(UTC).isoformat()
            self._write(ledger)
