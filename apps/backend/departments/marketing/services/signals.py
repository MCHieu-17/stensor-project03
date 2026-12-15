"""Reviewer corrections as evidence for changing the format rules (never changes rules by itself)."""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from ..models import PlanAttempt, Project, RuleSignal

MIN_TEXT = 10
MAX_IN_INSTRUCTION = 14
LINE_CHARS = 130


def record(project: Project, source: str, text: str) -> None:
    text = (text or "").strip()
    if len(text) < MIN_TEXT:
        return
    RuleSignal.objects.create(
        project=project,
        source=source,
        text=text[:2000],
        format_version=project.format_version,
    )


def open_signals():
    return RuleSignal.objects.filter(draft_id="")


def build_instruction(signals: list[RuleSignal]) -> str:
    """The brief for the format editor: what to look for, then the raw corrections."""
    labels = dict(RuleSignal.Source.choices)
    lines = [
        f"- [{labels.get(s.source, s.source)}] {' '.join(s.text.split())[:LINE_CHARS]}"
        for s in signals[:MAX_IN_INSTRUCTION]
    ]
    return (
        "Các góp ý gần đây của người duyệt (mới nhất trước). Tìm điểm chung: CHỈ đề xuất đổi luật "
        "khi từ 2 góp ý trở lên chỉ cùng một hướng. Góp ý riêng lẻ về nội dung một video thì bỏ qua "
        "và ghi vào warnings. Không đổi những phần luật không liên quan.\n" + "\n".join(lines)
    )[:1990]


def health(days: int = 30) -> dict:
    """How well the current rules work: rejected plans and corrections, over the last ``days``."""
    since = timezone.now() - timedelta(days=days)
    attempts = PlanAttempt.objects.filter(created_at__gte=since, status__in=["done", "failed"])
    total = attempts.count()
    done = attempts.filter(status="done")
    return {
        "days": days,
        "attempts": total,
        "failed": attempts.filter(status="failed").count(),
        "incomplete": done.exclude(error="").count(),  # finished with fewer than 3 plans
        "signalsOpen": open_signals().count(),
        "signalsTotal": RuleSignal.objects.filter(created_at__gte=since).count(),
    }
