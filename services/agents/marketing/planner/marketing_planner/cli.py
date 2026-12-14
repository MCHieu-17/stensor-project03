"""``python -m marketing_planner.cli check-plan "World model là gì"``: end-to-end planner run without Django."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from stensor_agent_kit import get_settings
from stensor_contracts.marketing.format import default_format_profile

from .deps import build_researcher, get_llm
from .limits import PlanLimits
from .planning.generate import generate_plans
from .planning.lint import lint_plan_final
from .settings import get_planner_settings
from .text import count_words


async def check_plan(idea: str, feedback: str, as_json: bool) -> int:
    settings, profile = get_planner_settings(), default_format_profile()
    limits = PlanLimits.from_profile(profile)
    llm = None if settings.mock_agents else get_llm()
    research = None
    if not settings.mock_agents:
        out = await build_researcher(settings, llm, get_settings().storage_root).collect(
            idea, feedback, "auto"
        )
        print(f"[research] {out.meta.status}: {out.meta.reason}", file=sys.stderr)
        research = out.record.bundle if out.record else None

    result = await generate_plans(
        llm, idea=idea, profile=profile, feedback=feedback, research=research,
        mock=settings.mock_agents,
    )  # fmt: skip
    if as_json:
        print(json.dumps(result.wire(), ensure_ascii=False, indent=2))
    for v in result.variants:
        words = sum(count_words(c.narration) for c in v.outline)
        errs = lint_plan_final(v, limits)
        print(
            f"- {v.platform:7} {len(v.outline)} chương · {words} từ · ~{v.est_duration_sec}s · "
            f"{'OK' if not errs else 'LỖI: ' + ' '.join(errs)}\n    {v.title}"
        )
    for line in result.failures:
        print(f"! {line}", file=sys.stderr)
    return 0 if len(result.variants) == 3 else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog="planner")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check-plan", help="Run research + 3 plan variants for an idea")
    p.add_argument("idea")
    p.add_argument("--feedback", default="")
    p.add_argument("--json", action="store_true")
    args = parser.parse_args()
    sys.exit(asyncio.run(check_plan(args.idea, args.feedback, args.json)))


if __name__ == "__main__":
    main()
