#!/usr/bin/env python3
"""Đo chất lượng và chi phí của các agent từ log LLM (storage/logs/llm/**).

Không gọi mạng, không đọc .env. Mỗi "lần chạy" là một cụm file log liền nhau theo thời gian
(khoảng trống > --gap giây thì tách cụm mới).

    python3 scripts/agent_eval.py                 # in bảng
    python3 scripts/agent_eval.py --json out.json # lưu để so trước/sau
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

STAMP = re.compile(r"-(\d{8}T\d{6})(\d*)\.json$")
FIX_LABELS = ("rewrite", "repair")


@dataclass
class Call:
    label: str
    at: datetime
    prompt_tokens: int
    completion_tokens: int
    messages: int  # > 2 nghĩa là phải gọi sửa lỗi JSON/schema
    content: str


@dataclass
class Run:
    agent: str
    start: str = ""
    calls: int = 0
    fix_calls: int = 0
    schema_retries: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    plans_written: int = 0
    over_budget_chapters: int = 0
    max_chapter_words: int = 0
    first_layouts: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def load(root: Path, agent: str) -> list[Call]:
    out: list[Call] = []
    for f in sorted((root / agent).glob("*.json")):
        m = STAMP.search(f.name)
        if not m:
            continue
        try:
            j = json.loads(f.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        usage = j.get("usage") or {}
        out.append(
            Call(
                label=f.name[: m.start()],
                at=datetime.strptime(m.group(1), "%Y%m%dT%H%M%S"),
                prompt_tokens=usage.get("prompt_tokens") or 0,
                completion_tokens=usage.get("completion_tokens") or 0,
                messages=len(j.get("messages") or []),
                content=j.get("content") or "",
            )
        )
    return sorted(out, key=lambda c: c.at)


def clusters(calls: list[Call], gap: float) -> list[list[Call]]:
    groups: list[list[Call]] = []
    for c in calls:
        if groups and (c.at - groups[-1][-1].at).total_seconds() <= gap:
            groups[-1].append(c)
        else:
            groups.append([c])
    return groups


def _json(content: str) -> dict | None:
    m = re.search(r"\{[\s\S]*\}", content)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def summarize(agent: str, group: list[Call], max_words: int) -> Run:
    run = Run(agent=agent, start=group[0].at.isoformat())
    for c in group:
        run.calls += 1
        run.tokens_in += c.prompt_tokens
        run.tokens_out += c.completion_tokens
        run.schema_retries += 1 if c.messages > 2 else 0
        if any(k in c.label for k in FIX_LABELS):
            run.fix_calls += 1
        data = _json(c.content)
        if data is None:
            continue
        if re.fullmatch(r"agent01-plan(-[ABC])?", c.label):
            run.plans_written += 1
            for chapter in data.get("outline") or []:
                words = len(str(chapter.get("narration", "")).split())
                run.max_chapter_words = max(run.max_chapter_words, words)
                run.over_budget_chapters += words > max_words
        if c.label.startswith("agent02-spec"):
            chapters = data.get("chapters") or []
            if chapters:
                run.first_layouts.append((chapters[0].get("scene") or {}).get("layout", "?"))
    return run


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="storage/logs/llm")
    ap.add_argument("--gap", type=float, default=90.0)
    ap.add_argument("--max-words", type=int, default=45, help="trần từ mỗi chương để đếm vượt")
    ap.add_argument("--json", help="ghi kết quả ra file")
    args = ap.parse_args()

    root = Path(args.root)
    runs: list[Run] = []
    for agent in ("planner", "producer"):
        calls = [c for c in load(root, agent) if not c.label.startswith("agent03")]
        for group in clusters(calls, args.gap):
            runs.append(summarize(agent, group, args.max_words))

    print(f"{'agent':9} {'bắt đầu':19} {'gọi':>4} {'sửa':>4} {'retry':>5} {'in':>7} {'out':>6}  ghi chú")
    for r in runs:
        notes = []
        if r.agent == "planner" and r.plans_written:
            notes.append(f"{r.plans_written} plan viết, {r.over_budget_chapters} chương > trần, max {r.max_chapter_words}t")
        if r.first_layouts:
            notes.append("layout đầu: " + ",".join(r.first_layouts))
        print(
            f"{r.agent:9} {r.start[:19]:19} {r.calls:>4} {r.fix_calls:>4} {r.schema_retries:>5} "
            f"{r.tokens_in:>7} {r.tokens_out:>6}  {'; '.join(notes)}"
        )
    planner = [r for r in runs if r.agent == "planner"]
    if planner:
        fix = sum(r.fix_calls for r in planner)
        total = sum(r.calls for r in planner)
        print(f"\nplanner: {fix}/{total} lần gọi là sửa lỗi ({100 * fix // max(1, total)}%), "
              f"token vào {sum(r.tokens_in for r in planner)}")
    if args.json:
        Path(args.json).write_text(json.dumps([asdict(r) for r in runs], ensure_ascii=False, indent=2), "utf-8")


if __name__ == "__main__":
    main()
